import json
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from engine import MODE_NAMES, OUTPUT, generate
from glass_style import install_glass_buttons, paint_glass
from history_store import records
from image_view import ImageViewer
from record_view import RecordPanel, load_record_image, select_to_copy


SIZES = {
    "横图 · 1536 × 864": (1536, 864),
    "横图 · 1920 × 1080（1080p）": (1920, 1080),
    "横图 · 2560 × 1440（2K）": (2560, 1440),
    "横图 · 1216 × 832": (1216, 832),
    "方图 · 1024 × 1024": (1024, 1024),
    "竖图 · 832 × 1216": (832, 1216),
    "竖图 · 864 × 1536": (864, 1536),
    "竖图 · 1080 × 1920": (1080, 1920),
    "竖图 · 1440 × 2560": (1440, 2560),
}
MODE_KEYS = {label: key for key, label in MODE_NAMES.items()}
BG, PANEL, INK = "#101113", "#1b1e23", "#e4e8ee"
EDGE, MUTED, ACCENT = "#30353d", "#9ca7b5", "#537ba9"


class App:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.worker = None
        self.closing = False
        self.original = None
        self.photo = None
        self.redraw = None
        self.rows = {}
        self.follow_latest = True
        self.viewer = None
        root.title("AIDraw · 本地文生图")
        root.geometry("1200x780")
        root.minsize(950, 650)
        root.configure(background=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=INK, font=("Microsoft YaHei UI", 10))
        style.configure("Muted.TLabel", foreground=MUTED)
        install_glass_buttons(root, style)
        for widget in ("TEntry", "TCombobox"):
            style.configure(widget, padding=5, fieldbackground=PANEL, foreground=INK,
                            background=PANEL, bordercolor=EDGE, lightcolor=PANEL,
                            darkcolor=PANEL, arrowcolor=MUTED, insertcolor=INK)
            style.map(widget, fieldbackground=[("readonly", PANEL)],
                      selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", INK)])
        style.configure("Treeview", rowheight=27, background=PANEL, fieldbackground=PANEL,
                        foreground=INK, bordercolor=EDGE, lightcolor=PANEL, darkcolor=PANEL)
        style.configure("Treeview.Heading", background="#242830", foreground=MUTED,
                        bordercolor=EDGE, lightcolor="#242830", darkcolor="#242830")
        style.map("Treeview.Heading", background=[("active", "#303640")])
        style.map("Treeview", background=[("selected", "#2c4059")],
                  foreground=[("selected", "#f2f6fd")])
        for scrollbar in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            style.configure(scrollbar, background="#333a46", troughcolor=BG,
                            arrowcolor=MUTED, bordercolor=BG, lightcolor="#333a46", darkcolor="#333a46")
            style.map(scrollbar, background=[("disabled", PANEL), ("active", "#475365")],
                      arrowcolor=[("disabled", "#566272")], lightcolor=[("disabled", PANEL)],
                      darkcolor=[("disabled", PANEL)])
        for name, value in {"background": PANEL, "foreground": INK, "selectBackground": "#2c4059",
                            "selectForeground": INK}.items():
            root.option_add(f"*TCombobox*Listbox.{name}", value)
        frame = ttk.Frame(root, padding=20)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, minsize=335)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(1, weight=1)
        self.status = tk.StringVar(value="等待输入关键词")
        self.header = tk.Canvas(frame, height=66, bg=BG, highlightthickness=0)
        self.header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self.header.bind("<Configure>", lambda _: self.draw_header())
        self.status.trace_add("write", lambda *_: self.draw_header())
        left = ttk.Frame(frame, padding=(0, 0, 16, 0))
        left.grid(row=1, column=0, sticky="nsew")
        ttk.Label(left, text="关键词或原始提示词").pack(anchor="w")
        self.keywords = self.text_box(left, 6)
        self.mode = tk.StringVar(value=MODE_NAMES["light"])
        self.size = tk.StringVar(value="横图 · 2560 × 1440（2K）")
        self.limit = tk.StringVar(value="0")
        self.add_choice(left, "提示词处理", self.mode, tuple(MODE_KEYS))
        self.rewrite_panel = ttk.Frame(left)
        ttk.Label(self.rewrite_panel, text="改写要求（必填）").pack(anchor="w")
        self.rewrite_text = self.text_box(self.rewrite_panel, 3)
        self.size_label = self.add_choice(left, "输出尺寸", self.size, tuple(SIZES))
        self.mode.trace_add("write", self.update_rewrite_field)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(6, 4))
        ttk.Label(row, text="张数（0 = 连续）").pack(side="left")
        ttk.Entry(row, textvariable=self.limit, width=7).pack(side="right")
        buttons = ttk.Frame(left)
        buttons.pack(fill="x", pady=(10, 12))
        self.start_button = ttk.Button(buttons, text="开始生图", style="GlassAccent.TButton", command=self.start)
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(buttons, text="停止循环", style="Glass.TButton",
                                      command=self.stop_after_current, state="disabled")
        self.stop_button.pack(side="left", padx=6)
        ttk.Button(buttons, text="输出目录", style="Glass.TButton", command=self.open_output).pack(side="left")
        ttk.Label(left, text="本轮提示词 JSON").pack(anchor="w")
        self.prompt_view = self.text_box(left, 9, expand=True)
        self.prompt_view.configure(state="disabled")
        select_to_copy(self.prompt_view)

        right = ttk.Frame(frame)
        right.grid(row=1, column=1, sticky="nsew")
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
        history_frame = ttk.Frame(right)
        history_frame.grid(row=3, column=0, columnspan=2, sticky="ew")
        history_frame.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(history_frame, columns=("time", "keywords", "mode", "size"),
                                 show="headings", height=6, selectmode="browse")
        for name, heading, width in (
            ("time", "时间", 142), ("keywords", "关键词", 255),
            ("mode", "提示词模式", 95), ("size", "尺寸", 108),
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
        root.after(100, self.process_events)

    @staticmethod
    def text_box(parent, height, expand=False):
        widget = tk.Text(parent, height=height, width=37, wrap="word", padx=8, pady=7,
                         relief="flat", bg=PANEL, fg=INK, insertbackground=INK,
                         selectbackground="#354b68", selectforeground=INK,
                         highlightthickness=1, highlightbackground=EDGE,
                         highlightcolor=ACCENT, font=("Microsoft YaHei UI", 10))
        widget.pack(fill="both" if expand else "x", expand=expand, pady=(4, 8))
        return widget

    @staticmethod
    def add_choice(parent, label, variable, values):
        caption = ttk.Label(parent, text=label)
        caption.pack(anchor="w")
        ttk.Combobox(parent, textvariable=variable, values=values, state="readonly").pack(fill="x", pady=(4, 8))
        return caption

    def update_rewrite_field(self, *_):
        if MODE_KEYS[self.mode.get()] == "rewrite":
            self.rewrite_panel.pack(fill="x", before=self.size_label)
        else:
            self.rewrite_panel.pack_forget()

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
        item = self.tree.insert("", position, values=(when, keywords, MODE_NAMES.get(row.get("mode"), "—"), size))
        self.rows[item] = row
        return item

    def select_record(self, _=None):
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
            self.root.after_cancel(self.redraw)
        self.redraw = self.root.after(45, self.draw)

    def draw_header(self):
        width, height = self.header.winfo_width(), self.header.winfo_height()
        if width < 200:
            return
        self.header.delete("all")
        paint_glass(self.header, width, height, header=True)
        self.header.create_text(20, height // 2, text="AIDraw", anchor="w",
                                fill=INK, font=("Microsoft YaHei UI", 22, "bold"))
        status = self.status.get()
        if len(status) > 125:
            status = status[:122] + "…"
        self.header.create_text(width - 20, height // 2, text=status, anchor="e",
                                width=width - 190, justify="right", fill="#bac9da",
                                font=("Microsoft YaHei UI", 10))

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
        self.viewer = ImageViewer(self.root, [self.rows[item] for item in items],
                                  items.index(selected[0]), OUTPUT)

    def show_prompt(self, content):
        self.prompt_view.configure(state="normal")
        self.prompt_view.delete("1.0", "end")
        self.prompt_view.insert("1.0", content)
        self.prompt_view.configure(state="disabled")

    def start(self):
        keywords = self.keywords.get("1.0", "end-1c")
        mode = MODE_KEYS[self.mode.get()]
        rewrite_request = self.rewrite_text.get("1.0", "end-1c").strip() if mode == "rewrite" else ""
        try:
            limit = int(self.limit.get())
            if not keywords.strip() or limit < 0:
                raise ValueError
        except ValueError:
            self.status.set("请输入关键词，张数填写 0 或正整数。")
            return
        if mode == "rewrite" and not rewrite_request:
            self.status.set("请输入改写要求，再开始生图。")
            self.rewrite_text.focus_set()
            return
        self.stop.clear()
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.status.set("正在检查本地服务")
        args = (keywords, SIZES[self.size.get()], limit, mode, rewrite_request)
        self.worker = threading.Thread(target=self.run, args=args, daemon=True)
        self.worker.start()

    def run(self, keywords, size, limit, mode, rewrite_request):
        def emit(event, value):
            self.events.put((event, value))
        try:
            count = generate(keywords, size, limit, self.stop, emit, mode, rewrite_request)
            emit("done", f"已结束 · 本轮生成 {count} 张")
        except Exception as error:
            emit("done", f"已停止 · {error}")

    def process_events(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "prompt":
                    self.show_prompt(value)
                elif kind == "image":
                    count, row = value
                    item = self.insert_record(row, 0)
                    if self.viewer is not None and self.viewer.window.winfo_exists():
                        self.viewer.append(row)
                    if self.follow_latest:
                        self.tree.selection_set(item)
                        self.tree.see(item)
                        self.select_record()
                    if not self.stop.is_set():
                        self.status.set(f"已生成 {count} 张")
                elif kind == "done":
                    self.worker = None
                    if self.closing:
                        self.root.destroy()
                        return
                    self.status.set(value)
                    self.start_button.configure(state="normal")
                    self.stop_button.configure(state="disabled")
                elif not self.stop.is_set():
                    self.status.set(value)
        except queue.Empty:
            pass
        self.root.after(100, self.process_events)

    def open_output(self):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        os.startfile(OUTPUT)

    def stop_after_current(self):
        self.stop.set()
        self.stop_button.configure(state="disabled")
        self.status.set("停止中 · 当前请求完成后结束")

    def close(self):
        if self.worker is None:
            self.root.destroy()
        else:
            self.closing = True
            self.stop_after_current()
