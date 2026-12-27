import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from PIL import Image, ImageOps, ImageTk

from ..config import OUTPUT
from ..services.workflows import MAX_REFERENCES
from .pose_editor import PoseEditor
from .theme import BG, INK, MUTED, PANEL
from .record_view import record_image_path


class ReferencePicker(ttk.Frame):
    def __init__(self, parent, selected_record, status):
        super().__init__(parent)
        self.selected_record = selected_record
        self.status = status
        self.items = []
        self.pose = None
        self.page = 0
        self.drag = None
        row = ttk.Frame(self)
        row.pack(fill="x", pady=(0, 5))
        for text, command in (("本地图", self.from_file), ("历史图", self.from_history)):
            ttk.Button(row, text=text, width=6, style="Glass.TButton", command=command).pack(side="left", padx=(0, 4))
        self.pose_button = ttk.Button(row, text="摆个姿势", width=8, style="Glass.TButton", command=self.edit_pose)
        self.pose_button.pack(side="left")
        self.off = ttk.Label(row, text="×", cursor="hand2", anchor="center", width=2,
                             font=("Arial", 14))
        self.off.bind("<Button-1>", lambda _: self.set_pose(None))
        self.strip = tk.Canvas(self, height=64, width=290, bg=BG, highlightthickness=0)
        self.strip.pack(fill="x", pady=(0, 5))
        self.strip.bind("<Configure>", self.draw)
        self.strip.bind("<ButtonPress-1>", self.press)
        self.strip.bind("<B1-Motion>", self.motion)
        self.strip.bind("<ButtonRelease-1>", self.drop)
        self.strip.bind("<MouseWheel>", lambda e: self.turn(1 if e.delta < 0 else -1))

    @property
    def paths(self):
        return tuple(item[0] for item in self.items)

    def edit_pose(self):
        if len(self.items) >= MAX_REFERENCES:
            self.status("姿势需要占用一个参考图位置，请先移除一张图。")
            return
        PoseEditor(self, self.pose, self.set_pose)

    def set_pose(self, pose):
        self.pose = pose
        if pose:
            self.pose_button.configure(text=pose.name + (" *" if pose.modified else ""),
                                       style="GlassAccent.TButton")
            self.off.pack(side="left", padx=(4, 0))
            self.status("已应用姿势，点击动作名继续调整，点击 × 关闭姿势。")
        else:
            self.pose_button.configure(text="摆个姿势", style="Glass.TButton")
            self.off.pack_forget()
            self.status("姿势已关闭")
        self.draw()

    def from_history(self):
        row = self.selected_record()
        path = record_image_path(row, OUTPUT) if row else None
        if path is None:
            self.status("请先在生成历史中选择一张仍可打开的图片。")
            return
        self.add([path])

    def from_file(self):
        selected = filedialog.askopenfilenames(
            parent=self, title="添加参考图（可多选）",
            filetypes=[("图片", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"), ("所有文件", "*.*")],
        )
        if selected:
            self.add(map(Path, selected))

    @property
    def names(self):
        return tuple(item[2] for item in self.items)

    def thumbnail(self, path, name):
        with Image.open(path) as source:
            preview = ImageOps.exif_transpose(source)
            preview.thumbnail((50, 58), Image.Resampling.LANCZOS)
            return path, ImageTk.PhotoImage(preview), name

    def replace(self, paths, names, pose):
        # Finish decoding before changing the current form.
        self.items = [self.thumbnail(path, name) for path, name in zip(paths, names, strict=True)]
        self.page = 0
        self.drag = None
        self.set_pose(pose)

    def add(self, paths):
        paths = list(dict.fromkeys(p for p in paths if p not in self.paths))
        if not paths:
            self.status("图片已在参考图中")
            return
        if len(paths) + len(self.items) + bool(self.pose) > MAX_REFERENCES:
            self.status(f"最多 {MAX_REFERENCES} 张参考图（含姿势），请减少选择数量。")
            return
        try:
            added = [self.thumbnail(path, path.name) for path in paths]
        except (OSError, ValueError) as error:
            self.status(f"无法打开参考图：{error}")
            return
        self.items.extend(added)
        self.page = (len(self.items)-1) // 5
        self.status("图 1 决定默认比例 · 拖动排序，点击右上角 × 移除")
        self.draw()

    def turn(self, delta):
        self.page = max(0, min(self.page + delta, (len(self.items)-1)//5))
        self.draw()

    def draw(self, _=None):
        c = self.strip
        c.delete("all")
        w = c.winfo_width()
        if not self.items:
            hint = "仅用姿势引导，也可添加参考图" if self.pose else "添加一张或多张图片 · 可选姿势"
            c.create_rectangle(1, 1, w-1, 63, outline="#354050", dash=(4, 3))
            c.create_text(w/2, 32, text=hint, fill=MUTED)
            return
        self.pitch = (w-40)/5
        for i, (_, photo, _) in enumerate(self.items):
            if i//5 != self.page:
                continue
            x = 20 + i%5 * self.pitch
            right = x + self.pitch - 3
            c.create_rectangle(x, 1, right, 63, fill=PANEL, outline="#608bc2" if i == 0 else "#354050")
            c.create_image((x+right)/2, 32, image=photo)
            c.create_rectangle(x+1, 44, x+22, 62, fill=BG, outline="")
            c.create_text(x+11, 53, text=str(i+1), fill=INK)
            c.create_oval(right-17, 2, right, 19, fill=BG, outline="")
            c.create_text(right-8, 10, text="×", fill=INK)
        if len(self.items) > 5:
            c.create_text(9, 32, text="‹", fill=INK if self.page else MUTED, font=("Arial", 18))
            c.create_text(w-9, 32, text="›", fill=MUTED if self.page else INK, font=("Arial", 18))

    def press(self, event):
        self.drag = None
        if not self.items:
            self.from_file()
            return
        if event.x < 20 or event.x >= self.strip.winfo_width()-20:
            self.turn(-1 if event.x < 20 else 1)
            return
        i = self.page*5 + int((event.x-20)/self.pitch)
        if i >= len(self.items):
            return
        if event.y <= 21 and (event.x-20) % self.pitch >= self.pitch-21:
            self.items.pop(i)
            self.turn(0)
            self.status(f"剩余 {len(self.items)} 张参考图")
        else:
            self.drag = i
            self.status(f"图 {i+1} · {self.items[i][2]} · 拖到左右箭头可跨页移动")

    def motion(self, event):
        if self.drag is not None:
            self.strip.delete("moving")
            self.strip.create_image(event.x, event.y, image=self.items[self.drag][1], tags="moving")

    def drop(self, event):
        self.strip.delete("moving")
        if self.drag is None:
            return
        start, self.drag = self.drag, None
        if not 0 <= event.y <= 64:
            return
        index = self.page*5 + int((event.x-20)//self.pitch)
        index = min(len(self.items)-1, max(0, index))
        self.items.insert(index, self.items.pop(start))
        self.page = index//5
        self.draw()
        self.status(f"图 {index+1} · {self.items[index][2]}")
