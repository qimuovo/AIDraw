import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk
from record_view import RecordPanel, load_record_image


class ImageViewer:
    def __init__(self, parent, rows, index, output):
        self.rows = list(rows)
        self.index = index
        self.output = output
        self.image = None
        self.photo = None
        self.zoom = 1.0
        self.fit_mode = True
        self.pending = None
        self.frame_timer = None
        self.quality_timer = None
        self.wheel_steps = 0.0
        self.drag_position = None
        self.image_item = None
        self.image_rect = None
        parent.update_idletasks()
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title("AIDraw · 图片查看")
        self.window.configure(bg="#101113")
        self.window.transient(parent)
        self.window.minsize(760, 380)
        width = max(760, min(parent.winfo_width() - 48, 1420))
        height = max(340, min(parent.winfo_height() - 48, 980))
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        self.window.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
        self.window.columnconfigure(0, weight=1)
        self.window.rowconfigure(1, weight=1)
        bar = ttk.Frame(self.window, padding=8)
        bar.grid(row=0, column=0, columnspan=3, sticky="ew")
        self.previous_button = ttk.Button(bar, text="‹", width=3, style="Glass.TButton",
                                          command=lambda: self.navigate(-1))
        self.previous_button.pack(side="left", padx=(0, 3))
        self.position = ttk.Label(bar, width=9, anchor="center")
        self.position.pack(side="left")
        self.next_button = ttk.Button(bar, text="›", width=3, style="Glass.TButton",
                                      command=lambda: self.navigate(1))
        self.next_button.pack(side="left", padx=(3, 13))
        for label, callback in (
            ("缩小 −", lambda: self.change(0.8)),
            ("放大 +", lambda: self.change(1.25)),
            ("适应窗口", self.fit),
            ("实际大小", lambda: self.set_zoom(1.0)),
        ):
            ttk.Button(bar, text=label, style="Glass.TButton", command=callback).pack(side="left", padx=3)
        self.info = ttk.Label(bar)
        self.info.pack(side="right", padx=8)
        self.canvas = tk.Canvas(self.window, background="#090a0c", highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.record = RecordPanel(self.window)
        self.record.grid(row=1, column=2, rowspan=2, sticky="ns", padx=(4, 12), pady=(0, 12))
        horizontal = ttk.Scrollbar(self.window, orient="horizontal",
                                   command=lambda *args: self.scroll("x", *args))
        vertical = ttk.Scrollbar(self.window, orient="vertical",
                                 command=lambda *args: self.scroll("y", *args))
        horizontal.grid(row=2, column=0, sticky="ew")
        vertical.grid(row=1, column=1, sticky="ns")
        self.canvas.configure(xscrollcommand=horizontal.set, yscrollcommand=vertical.set)
        self.canvas.bind("<Configure>", self.schedule_redraw)
        self.canvas.bind("<MouseWheel>", self.wheel)
        self.canvas.bind("<ButtonPress-1>", lambda e: self.canvas.scan_mark(e.x, e.y))
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.finish_drag)
        self.window.bind("<Escape>", lambda _: self.close())
        self.window.bind("<Left>", lambda event: self.arrow(event, -1))
        self.window.bind("<Right>", lambda event: self.arrow(event, 1))
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.deiconify()
        self.window.wait_visibility()
        self.window.update_idletasks()
        if x < 0 or y < 0:
            # Tk interprets negative offsets relative to the right/bottom of the screen.
            from ctypes import windll
            from ctypes.wintypes import HWND
            windll.user32.SetWindowPos(HWND(int(self.window.tk.call("wm", "frame", self.window._w), 0)),
                                      None, x, y, 0, 0, 0x0015)
        self.show(index)
        self.window.lift(parent)
        self.canvas.focus_set()

    def arrow(self, event, delta):
        if not isinstance(event.widget, tk.Text):
            self.navigate(delta)
            return "break"

    def navigate(self, delta):
        index = self.index + delta
        if 0 <= index < len(self.rows):
            self.show(index)

    def append(self, row):
        self.rows.append(row)
        self.update_navigation()

    def update_navigation(self):
        self.position.configure(text=f"{self.index + 1} / {len(self.rows)}")
        self.previous_button.configure(state="normal" if self.index > 0 else "disabled")
        self.next_button.configure(state="normal" if self.index + 1 < len(self.rows) else "disabled")

    def show(self, index):
        self.cancel_interaction()
        self.canvas.delete("all")
        self.image_item = None
        self.image_rect = None
        self.index = index
        row = self.rows[index]
        self.record.show(row)
        self.image = load_record_image(row, self.output)
        self.photo = None
        self.update_navigation()
        self.fit()

    def close(self):
        self.cancel_interaction()
        if self.pending is not None:
            self.window.after_cancel(self.pending)
        self.window.destroy()

    def schedule_redraw(self, _=None):
        if self.pending is not None:
            self.window.after_cancel(self.pending)
        self.pending = self.window.after(65, self.redraw)

    def redraw(self):
        self.pending = None
        if self.fit_mode:
            self.fit()
        else:
            self.render(self.zoom, self.center())

    def change(self, ratio):
        self.set_zoom(self.zoom * ratio)

    def set_zoom(self, zoom):
        if self.image is None:
            return
        self.cancel_interaction()
        self.fit_mode = False
        self.render(zoom, self.center())

    def center(self):
        x0, x1 = self.canvas.xview()
        y0, y1 = self.canvas.yview()
        return (x0 + x1) / 2, (y0 + y1) / 2

    def wheel(self, event):
        if self.image is not None and event.delta:
            self.fit_mode = False
            self.wheel_steps += event.delta / 120
            self.schedule_interaction()
        return "break"

    def scroll(self, axis, *args):
        if axis == "x":
            self.canvas.xview(*args)
        else:
            self.canvas.yview(*args)
        self.paint_visible(fast=True)
        self.schedule_quality()

    def drag(self, event):
        if self.image is None:
            return
        self.drag_position = (event.x, event.y)
        self.schedule_interaction()

    def finish_drag(self, _):
        if self.drag_position is not None and self.frame_timer is not None:
            self.window.after_cancel(self.frame_timer)
            self.interaction_frame()

    def schedule_interaction(self):
        if self.frame_timer is None:
            self.frame_timer = self.window.after(20, self.interaction_frame)
        self.schedule_quality()

    def schedule_quality(self):
        if self.quality_timer is not None:
            self.window.after_cancel(self.quality_timer)
        self.quality_timer = self.window.after(140, self.finish_interaction)

    def interaction_frame(self):
        self.frame_timer = None
        steps, self.wheel_steps = self.wheel_steps, 0.0
        position, self.drag_position = self.drag_position, None
        if position is not None:
            self.canvas.scan_dragto(*position, gain=1)
        if steps:
            self.render(self.zoom * 1.25 ** max(-24, min(24, steps)), self.center(), fast=True)
        else:
            self.paint_visible(fast=True)

    def finish_interaction(self):
        self.quality_timer = None
        self.paint_visible()

    def cancel_interaction(self):
        for timer in (self.frame_timer, self.quality_timer):
            if timer is not None:
                self.window.after_cancel(timer)
        self.frame_timer = self.quality_timer = None
        self.wheel_steps = 0.0
        self.drag_position = None

    def fit(self):
        self.cancel_interaction()
        self.fit_mode = True
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if self.image is None:
            self.canvas.delete("all")
            self.canvas.create_text(w // 2, h // 2, text="图片文件不可用", fill="#9ca7b5")
            self.canvas.configure(scrollregion=(0, 0, w, h))
            self.info.configure(text="")
        elif w > 32 and h > 32:
            self.render(min((w - 16) / self.image.width, (h - 16) / self.image.height))

    def render(self, zoom, center=(0.5, 0.5), *, fast=False):
        if self.image is None:
            return
        self.zoom = min(4.0, 8192 / max(self.image.size), max(0.03, zoom))
        width, height = (max(1, round(dimension * self.zoom)) for dimension in self.image.size)
        view_width, view_height = self.canvas.winfo_width(), self.canvas.winfo_height()
        area_width = max(width, view_width)
        area_height = max(height, view_height)
        self.image_rect = ((area_width - width) // 2, (area_height - height) // 2, width, height)
        self.canvas.configure(scrollregion=(0, 0, area_width, area_height))
        self.canvas.xview_moveto(max(0, center[0] - view_width / (2 * area_width)))
        self.canvas.yview_moveto(max(0, center[1] - view_height / (2 * area_height)))
        self.info.configure(text=f"{self.zoom:.0%}   {self.image.width} × {self.image.height}")
        self.paint_visible(fast)

    def paint_visible(self, fast=False):
        if self.image is None or self.image_rect is None:
            return
        x, y, width, height = self.image_rect
        span_x = int(self.canvas.canvasx(0))
        span_y = int(self.canvas.canvasy(0))
        margin = 48
        left, top = max(x, span_x - margin), max(y, span_y - margin)
        right = min(x + width, span_x + self.canvas.winfo_width() + margin)
        bottom = min(y + height, span_y + self.canvas.winfo_height() + margin)
        if right <= left or bottom <= top:
            if self.image_item is not None:
                self.canvas.itemconfigure(self.image_item, state="hidden")
            return
        sx, sy = self.image.width / width, self.image.height / height
        box = ((left - x) * sx, (top - y) * sy,
               min(self.image.width, (right - x) * sx),
               min(self.image.height, (bottom - y) * sy))
        method = Image.Resampling.BILINEAR if fast else Image.Resampling.LANCZOS
        tile = self.image.resize((right - left, bottom - top), method, box=box)
        self.photo = ImageTk.PhotoImage(tile)
        if self.image_item is None:
            self.image_item = self.canvas.create_image(left, top, anchor="nw", image=self.photo)
        else:
            self.canvas.coords(self.image_item, left, top)
            self.canvas.itemconfigure(self.image_item, image=self.photo, state="normal")
