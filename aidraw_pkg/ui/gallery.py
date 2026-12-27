import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from ..config import OUTPUT
from ..services.ollama import MODE_NAMES
from ..storage.history import records
from .glass_style import paint_glass
from .image_view import ImageViewer
from .record_view import RecordPanel, load_record_image
from .theme import BG, MUTED


class Gallery(ttk.Frame):
    def __init__(self, parent, repeat):
        super().__init__(parent)
        self.original = self.photo = self.redraw = self.viewer = None
        self.rows = {}
        self.follow_latest = True
        right = self
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)
        bar = ttk.Frame(right)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        self.caption = tk.StringVar(value="图片预览")
        ttk.Label(bar, textvariable=self.caption).pack(side="left")
        ttk.Button(bar, text="放大查看", style="Glass.TButton", command=self.open_viewer).pack(side="right")
        self.preview = tk.Canvas(right, bg=BG, highlightthickness=0)
        self.preview.grid(row=1, column=0, sticky="nsew")
        self.preview.bind("<Configure>", self.schedule_draw)
        self.preview.bind("<Double-Button-1>", lambda _: self.open_viewer())
        self.record = RecordPanel(right)
        self.record.grid(row=1, column=1, sticky="ns")
        history_bar = ttk.Frame(right)
        history_bar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 4))
        ttk.Label(history_bar, text="生成历史").pack(side="left")
        ttk.Button(history_bar, text="刷新", style="Glass.TButton", command=self.load_history).pack(side="right")
        self.running = False
        self.actions = []
        for label, same in (("一键复刻", True), ("再来一张", False)):
            action = ttk.Button(history_bar, text=label, style="Glass.TButton",
                                command=lambda fixed=same: repeat(fixed))
            action.pack(side="right", padx=(0, 6))
            self.actions.append(action)
        history_frame = ttk.Frame(right)
        history_frame.grid(row=3, column=0, columnspan=2, sticky="ew")
        history_frame.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(history_frame, columns=("time", "keywords", "mode", "size"),
                                 show="headings", height=6, selectmode="browse")
        for name, heading, width in (
            ("time", "时间", 142), ("keywords", "关键词", 150),
            ("mode", "提示词模式", 95), ("size", "尺寸", 110),
        ):
            self.tree.heading(name, text=heading)
            self.tree.column(name, width=width, stretch=name == "keywords")
        self.tree.grid(row=0, column=0, sticky="ew")
        scroll = ttk.Scrollbar(history_frame, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<<TreeviewSelect>>", self.select_record)
        self.tree.bind("<Double-Button-1>", self.open_history_image)
        self.load_history()

    def load_history(self):
        selected = self.tree.selection()
        selected_job = self.rows.get(selected[0], {}).get("prompt_id") if selected else None
        self.tree.delete(*self.tree.get_children())
        self.rows.clear()
        for row in reversed(list(records())):
            item = self.insert_record(row, "end")
            if selected_job and selected_job == row.get("prompt_id"):
                self.tree.selection_set(item)
        items = self.tree.get_children()
        if items and not self.tree.selection():
            self.tree.selection_set(items[0])
        self.select_record()

    def insert_record(self, row, position):
        size = f'{row.get("width", "—")} × {row.get("height", "—")}'
        keywords = " ".join((row.get("keywords") or "").split())
        when = (row.get("time") or "").replace("T", " ")[:19]
        mode = row.get("replay") or MODE_NAMES.get(row.get("mode"), "—")
        item = self.tree.insert("", position, values=(when, keywords, mode, size))
        self.rows[item] = row
        return item

    def set_running(self, running):
        self.running = running
        enabled = not running and self.selected_record() is not None
        for action in self.actions:
            action.configure(state="normal" if enabled else "disabled")

    def select_record(self, _=None):
        self.set_running(self.running)
        selected = self.tree.selection()
        if not selected:
            self.record.show(None)
            self.original = None
            self.caption.set("图片预览")
            self.schedule_draw()
            return
        self.follow_latest = selected[0] == self.tree.get_children()[0]
        row = self.rows[selected[0]]
        self.record.show(row)
        filename = (row.get("image") or {}).get("filename", "")
        self.original = load_record_image(row, OUTPUT)
        if self.original is not None:
            self.caption.set(f"{filename} · 双击放大")
        else:
            self.caption.set("历史记录存在，图片文件不可用")
        self.schedule_draw()

    def open_history_image(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.select_record()
            self.open_viewer()

    def schedule_draw(self, _=None):
        if self.redraw is not None:
            self.after_cancel(self.redraw)
        self.redraw = self.after(45, self.draw)

    def draw(self):
        self.redraw = None
        width, height = self.preview.winfo_width(), self.preview.winfo_height()
        self.preview.delete("all")
        paint_glass(self.preview, width, height)
        if self.original is None:
            self.photo = None
            self.preview.create_text(width // 2, height // 2, text="生成后或选择历史记录即可预览",
                                     fill=MUTED, font=("Microsoft YaHei UI", 11))
            return
        image = self.original.copy()
        image.thumbnail((max(1, width - 24), max(1, height - 24)), Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(image)
        self.preview.create_image(width // 2, height // 2, image=self.photo)

    def open_viewer(self):
        selected = self.tree.selection()
        if not selected:
            return
        items = list(reversed(self.tree.get_children()))
        if self.viewer is not None and self.viewer.window.winfo_exists():
            self.viewer.close()
        self.viewer = ImageViewer(self.winfo_toplevel(), [self.rows[item] for item in items],
                                  items.index(selected[0]), OUTPUT)


    def selected_record(self):
        selected = self.tree.selection()
        return self.rows.get(selected[0]) if selected else None

    def add_image(self, row):
        item = self.insert_record(row, 0)
        if self.viewer is not None and self.viewer.window.winfo_exists():
            self.viewer.append(row)
        if self.follow_latest or row.get("replay"):
            self.tree.selection_set(item)
            self.tree.see(item)
            self.select_record()
