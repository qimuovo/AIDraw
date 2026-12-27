import tkinter as tk
from tkinter import ttk

from .record_view import RecordPanel, load_record_image
from .zoom_viewport import ZoomViewport


class ImageViewer:
    def __init__(self, parent, rows, index, output):
        self.rows = list(rows)
        self.index = index
        self.output = output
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
            ("缩小 −", lambda: self.viewport.change(0.8)),
            ("放大 +", lambda: self.viewport.change(1.25)),
            ("适应窗口", lambda: self.viewport.fit()),
            ("实际大小", lambda: self.viewport.set_zoom(1.0)),
        ):
            ttk.Button(bar, text=label, style="Glass.TButton", command=callback).pack(side="left", padx=3)
        self.info = ttk.Label(bar)
        self.info.pack(side="right", padx=8)
        self.viewport = ZoomViewport(self.window, self.info)
        self.record = RecordPanel(self.window)
        self.record.grid(row=1, column=2, rowspan=2, sticky="ns", padx=(4, 12), pady=(0, 12))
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
        self.viewport.canvas.focus_set()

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
        self.index = index
        row = self.rows[index]
        self.record.show(row)
        self.viewport.show(load_record_image(row, self.output))
        self.update_navigation()

    def close(self):
        self.viewport.close()
        self.window.destroy()
