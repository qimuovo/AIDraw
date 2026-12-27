import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, ttk

from ..config import OUTPUT
from ..services.generation import generate
from ..services.replay import restore
from .controls import Controls
from .gallery import Gallery
from .glass_style import paint_glass
from .theme import BG, INK, install


class App:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.worker = None
        self.closing = False
        root.title("AIDraw · 本地图片生成")
        root.geometry("1200x810")
        root.minsize(950, 760)
        root.configure(background=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        install(root)
        frame = ttk.Frame(root, padding=20)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, minsize=330)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(1, weight=1)
        self.status = tk.StringVar(value="等待输入提示词")
        self.header = tk.Canvas(frame, height=61, bg=BG, highlightthickness=0)
        self.header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        self.header.bind("<Configure>", lambda _: self.draw_header())
        self.status.trace_add("write", lambda *_: self.draw_header())
        self.gallery = Gallery(frame, self.repeat)
        self.gallery.grid(row=1, column=1, sticky="nsew")
        self.controls = Controls(frame, self.gallery.selected_record, self.status.set,
                                 self.start, self.stop_after_current, self.open_output)
        self.controls.grid(row=1, column=0, sticky="nsew")
        root.after(100, self.process_events)

    def draw_header(self):
        width, height = self.header.winfo_width(), self.header.winfo_height()
        if width < 200:
            return
        self.header.delete("all")
        paint_glass(self.header, width, height, header=True)
        self.header.create_text(20, height // 2, text="AIDraw", anchor="w", fill=INK,
                                font=("Microsoft YaHei UI", 22, "bold"))
        status = self.status.get()
        if len(status) > 125:
            status = status[:122] + "…"
        self.header.create_text(width - 20, height // 2, text=status, anchor="e",
                                width=width - 190, justify="right", fill="#bac9da",
                                font=("Microsoft YaHei UI", 10))

    def repeat(self, same_seed):
        def locate(name):
            return filedialog.askopenfilename(parent=self.root, title=f"旧记录 · 请定位原图 {name}")

        if self.worker is not None:
            return
        row = self.gallery.selected_record()
        try:
            job = restore(row, same_seed, locate)
            if same_seed:
                self.controls.fill(job, row.get("rewrite_request", ""))
                self.status.set("已载入复刻参数 · 可编辑，清空种子可随机生成，确认后点「开始生图」")
                return
        except (ValueError, OSError, KeyError, TypeError) as error:
            self.status.set(str(error))
            return
        self.start(job)

    def start(self, job=None):
        if self.worker is not None:
            return
        try:
            job = job or self.controls.job()
        except (ValueError, OSError, KeyError, TypeError) as error:
            self.status.set(str(error))
            return
        self.stop.clear()
        self.controls.set_running(True)
        self.gallery.set_running(True)
        self.status.set("正在检查本地服务")
        self.worker = threading.Thread(target=self.run, args=(job,), daemon=True)
        self.worker.start()

    def run(self, job):
        def emit(event, value):
            self.events.put((event, value))

        try:
            count = generate(job, self.stop, emit)
            emit("done", f"已结束 · 本轮生成 {count} 张")
        except Exception as error:
            emit("done", f"已停止 · {error}")

    def process_events(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "prompt":
                    self.controls.show_prompt(value)
                elif kind == "image":
                    count, row = value
                    self.gallery.add_image(row)
                    if not self.stop.is_set():
                        self.status.set(f"已生成 {count} 张")
                elif kind == "done":
                    self.worker = None
                    if self.closing:
                        self.root.destroy()
                        return
                    self.status.set(value)
                    self.controls.set_running(False)
                    self.gallery.set_running(False)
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
        self.controls.stop_button.configure(state="disabled")
        self.status.set("停止中 · 当前请求完成后结束")

    def close(self):
        if self.worker is None:
            self.root.destroy()
        else:
            self.closing = True
            self.stop_after_current()
