import tkinter as tk
from tkinter import ttk

from ..pose import BONES, COLORS, HEIGHT, PRESETS, WIDTH, Pose
from .theme import BG, INK


class PoseEditor(tk.Toplevel):
    def __init__(self, parent, current, on_apply):
        super().__init__(parent)
        self.withdraw()
        owner = parent.winfo_toplevel()
        self.title("摆个姿势 · AIDraw")
        self.transient(owner)
        self.resizable(False, False)
        self.configure(bg=BG, padx=16, pady=16)
        self.on_apply = on_apply
        self.drag = None
        self.canvas = tk.Canvas(self, width=WIDTH, height=HEIGHT, bg="#050609",
                                highlightthickness=0, cursor="crosshair")
        self.canvas.pack(side="left")
        self.canvas.bind("<ButtonPress-1>", self.pick)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        panel = ttk.Frame(self, padding=(18, 0, 0, 0))
        panel.pack(side="left", fill="y")
        ttk.Label(panel, text="摆个姿势", font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w")
        ttk.Label(panel, text="拖动圆点微调关节", style="Muted.TLabel").pack(anchor="w", pady=(3, 12))
        self.buttons = {}
        for name in PRESETS:
            button = ttk.Button(panel, text=name, command=lambda n=name: self.preset(n))
            button.pack(fill="x", pady=3)
            self.buttons[name] = button
        ttk.Button(panel, text="重置动作", style="Glass.TButton",
                   command=lambda: self.preset(self.name)).pack(fill="x", pady=(14, 0))
        ttk.Button(panel, text="应用姿势", style="GlassAccent.TButton",
                   command=self.apply).pack(side="bottom", fill="x")
        ttk.Button(panel, text="取消", style="Glass.TButton",
                   command=self.destroy).pack(side="bottom", fill="x", pady=6)
        ttk.Label(panel, text="姿势仅作参考\n实际效果取决于模型", style="Muted.TLabel").pack(
            side="bottom", anchor="w", pady=8)
        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Return>", lambda _: self.apply())
        self.preset(current.name if current else "站立", current.points if current else None)
        self.update_idletasks()
        x = owner.winfo_rootx() + (owner.winfo_width() - self.winfo_reqwidth()) // 2
        y = owner.winfo_rooty() + (owner.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.grab_set()

    def preset(self, name, points=None):
        self.name = name
        self.points = list(points or PRESETS[name])
        for key, button in self.buttons.items():
            button.configure(style="GlassAccent.TButton" if key == name else "Glass.TButton")
        self.draw()

    def draw(self):
        c = self.canvas
        c.delete("all")
        for x in range(30, WIDTH, 30):
            for y in range(30, HEIGHT, 30):
                c.create_line(x, y, x + 2, y, fill="#222831", width=2)
        for color, (a, b) in zip(COLORS, BONES):
            c.create_line(*self.points[a], *self.points[b], fill=color, width=5, capstyle="round")
        for i, (x, y) in enumerate(self.points):
            r = 8 if i == self.drag else 5
            c.create_oval(x-r, y-r, x+r, y+r, fill=COLORS[i], outline=INK, activewidth=3)

    def pick(self, event):
        distances = [(x-event.x)**2 + (y-event.y)**2 for x, y in self.points]
        if min(distances) <= 15**2:
            self.drag = distances.index(min(distances))
            self.draw()

    def move(self, event):
        if self.drag is not None:
            self.points[self.drag] = (min(WIDTH-7, max(7, event.x)), min(HEIGHT-7, max(7, event.y)))
            self.draw()

    def release(self, _):
        self.drag = None
        self.draw()

    def apply(self):
        self.on_apply(Pose(self.name, tuple(self.points)))
        self.destroy()
