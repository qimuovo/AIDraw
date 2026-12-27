import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from .tiles import TileLayer


class ZoomViewport:
    def __init__(self, window, info):
        self.window = window
        self.info = info
        self.image = None
        self.photo = None
        self.zoom = 1.0
        self.fit_mode = True
        self.pending = None
        self.frame_timer = None
        self.quality_timer = None
        self.wheel_steps = 0.0
        self.image_item = None
        self.image_rect = None
        self.canvas = tk.Canvas(self.window, background="#090a0c", highlightthickness=0)
        self.tiles = TileLayer(self.canvas)
        self.canvas.grid(row=1, column=0, sticky="nsew")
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

    def show(self, image):
        self.cancel_interaction()
        self.tiles.clear()
        self.canvas.delete("all")
        self.image_item = None
        self.image_rect = None
        self.photo = None
        self.image = image
        self.fit()

    def close(self):
        self.tiles.clear()
        self.cancel_interaction()
        if self.pending is not None:
            self.window.after_cancel(self.pending)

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
            self.pointer = event.x, event.y
            if self.frame_timer is None:
                self.frame_timer = self.window.after(12, self.zoom_frame)
        return "break"

    def scroll(self, axis, *args):
        (self.canvas.xview if axis == "x" else self.canvas.yview)(*args)
        self.paint_pan()

    def drag(self, event):
        if self.image_rect:
            self.canvas.scan_dragto(event.x, event.y, gain=1)
            self.paint_pan()

    def paint_pan(self):
        if self.image_rect is None:
            return
        if self.tiles.rect is None:
            self.finish_zoom()
        else:
            self.tiles.paint()

    def zoom_frame(self):
        self.frame_timer = None
        steps, self.wheel_steps = self.wheel_steps, 0.0
        if not self.image_rect:
            return
        x, y, w, h = self.image_rect
        px, py = self.pointer
        anchor = ((self.canvas.canvasx(px)-x)/w, (self.canvas.canvasy(py)-y)/h)
        self.render(self.zoom * 1.25 ** max(-24, min(24, steps)), anchor, fast=True)
        if self.quality_timer is not None:
            self.window.after_cancel(self.quality_timer)
        self.quality_timer = self.window.after(105, self.finish_zoom)

    def finish_zoom(self):
        if self.quality_timer is not None:
            self.window.after_cancel(self.quality_timer)
            self.quality_timer = None
        self.tiles.start(self.image, self.image_rect)
        if self.image_item is not None:
            self.canvas.delete(self.image_item)
            self.image_item = self.photo = None

    def cancel_interaction(self):
        for timer in (self.frame_timer, self.quality_timer):
            if timer is not None:
                self.window.after_cancel(timer)
        self.frame_timer = self.quality_timer = None
        self.wheel_steps = 0.0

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
        px, py = self.pointer if fast else (view_width / 2, view_height / 2)
        x, y = self.image_rect[:2]
        self.canvas.xview_moveto((x + width * center[0] - px) / area_width)
        self.canvas.yview_moveto((y + height * center[1] - py) / area_height)
        self.info.configure(text=f"{self.zoom:.0%}   {self.image.width} × {self.image.height}")
        if fast:
            self.tiles.clear()
            self.preview_zoom()
        else:
            self.finish_zoom()

    def preview_zoom(self):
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
        method = Image.Resampling.BILINEAR
        tile = self.image.resize((right - left, bottom - top), method, box=box)
        self.photo = ImageTk.PhotoImage(tile)
        if self.image_item is None:
            self.image_item = self.canvas.create_image(left, top, anchor="nw", image=self.photo)
        else:
            self.canvas.coords(self.image_item, left, top)
            self.canvas.itemconfigure(self.image_item, image=self.photo, state="normal")
