import queue
import threading
import tkinter as tk
from tkinter import ttk

from ..services import loras
from .dialogs import Dialog, button
from .theme import BG, INK, MUTED, PANEL


class AdapterRow(ttk.Frame):
    def __init__(self, parent, item, move):
        super().__init__(parent, padding=(0, 5))
        self.name = item.name
        self.enabled = item.enabled
        self.weight = tk.StringVar(value=str(item.weight))
        self.triggers = tk.StringVar(value=item.triggers)
        self.toggle = ttk.Button(self, width=5, command=self.flip)
        self.toggle.grid(row=0, column=0, padx=(0, 8))
        self.label = ttk.Label(self, text=item.name, width=32, wraplength=250)
        self.label.grid(row=0, column=1, sticky="w")
        self.entry = ttk.Entry(self, width=7, textvariable=self.weight, justify="center")
        self.entry.grid(row=0, column=2, padx=(6, 8))
        ttk.Entry(self, textvariable=self.triggers, width=28).grid(row=0, column=3, sticky="ew")
        for col, delta, text in ((4, -1, "↑"), (5, 1, "↓")):
            arrow = tk.Label(self, text=text, bg=BG, fg=MUTED, cursor="hand2",
                             font=("Segoe UI", 14), width=2)
            arrow.grid(row=0, column=col, padx=(4, 0))
            arrow.bind("<Button-1>", lambda _, step=delta: move(self, step))
            arrow.bind("<Enter>", lambda e: e.widget.configure(fg=INK, bg=PANEL))
            arrow.bind("<Leave>", lambda e: e.widget.configure(fg=MUTED, bg=BG))
        self.columnconfigure(3, weight=1)
        self.refresh()

    def flip(self):
        self.enabled = not self.enabled
        self.refresh()

    def refresh(self):
        self.toggle.configure(text="已开" if self.enabled else "已关",
                              style="GlassAccent.TButton" if self.enabled else "Glass.TButton")

    def read(self):
        try:
            weight = float(self.weight.get().strip())
        except ValueError:
            raise ValueError(f"请为 {self.name} 填写数字权重。") from None
        return loras.Lora(self.name, weight, self.enabled, self.triggers.get().strip())


class LoraManager(Dialog):
    def __init__(self, parent, stack, callback):
        super().__init__(parent, "文生图 LoRA")
        self.callback = callback
        self.rows = []
        self.original = {entry.name for entry in stack}
        self.available = set()
        self.result = queue.Queue()
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="LoRA 管理", font=("Microsoft YaHei UI", 15, "bold")).pack(side="left")
        self.refresh_button = button(top, "刷新", self.scan, side="right")
        self.search = tk.StringVar()
        ttk.Entry(top, textvariable=self.search, width=24).pack(side="right", padx=6)
        ttk.Label(top, text="搜索", style="Muted.TLabel").pack(side="right")
        ttk.Label(self, text="WinPic  ·  从上到下叠加，仅加载模型权重。请确认与 Krea 2 兼容。",
                  style="Muted.TLabel").pack(anchor="w", pady=(6, 14))
        self.notice = ttk.Label(self, style="Muted.TLabel", wraplength=740)
        self.notice.pack(anchor="w", pady=(0, 4))
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(6, 2))
        for label, offset in (("状态", 0), ("模型文件", 85), ("权重", 348), ("触发词 · 可选", 428), ("顺序", 694)):
            ttk.Label(header, text=label, style="Muted.TLabel").place(x=offset, y=0)
        header.configure(height=23)
        area = ttk.Frame(self)
        area.pack(fill="both")
        self.canvas = tk.Canvas(area, width=756, height=302, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(area, command=self.canvas.yview)
        scroll.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.table = ttk.Frame(self.canvas)
        self.window = self.canvas.create_window(0, 0, anchor="nw", window=self.table)
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.window, width=e.width))
        self.table.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.bind("<MouseWheel>", self.wheel)
        self.search.trace_add("write", lambda *_: self.layout())
        for item in stack:
            self.rows.append(AdapterRow(self.table, item, self.move))
        self.layout()
        ttk.Label(self, text="权重为 0 或关闭时，模型和触发词均不生效。多个触发词用逗号分隔。",
                  style="Muted.TLabel").pack(anchor="w", pady=10)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        button(bar, "全部关闭", self.disable_all)
        self.apply_button = button(bar, "应用配置", self.apply, True, "right")
        button(bar, "取消", self.destroy, side="right")
        self.present()
        self.scan()

    def wheel(self, event):
        if self.table.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def scan(self):
        self.refresh_button.configure(state="disabled")
        self.apply_button.configure(state="disabled")
        self.notice.configure(text="正在读取本地 LoRA…")
        inbox = self.result

        def fetch():
            try:
                inbox.put(loras.scan())
            except OSError as error:
                inbox.put(error)

        threading.Thread(target=fetch, daemon=True).start()
        self.after(40, self.receive)

    def receive(self):
        if self.result.empty():
            self.after(50, self.receive)
            return
        result = self.result.get()
        if isinstance(result, OSError):
            self.refresh_button.configure(state="normal")
            self.notice.configure(text=f"扫描失败 · {result}")
            return
        names, online = result
        self.available = set(names)
        known = {row.name for row in self.rows}
        for name in names:
            if name not in known:
                self.rows.append(AdapterRow(self.table, loras.Lora(name, enabled=False), self.move))
        for row in self.rows:
            missing = row.name not in self.available
            row.label.configure(text=("未找到 · " if missing else "") + row.name,
                                foreground="#edb998" if missing else INK)
        source = "ComfyUI" if online else "离线 · 本地目录"
        self.notice.configure(text=f"{source}  ·  {len(names)} 个文件" if names else "未发现 LoRA，请检查 models/loras 后刷新。")
        self.refresh_button.configure(state="normal")
        self.apply_button.configure(state="normal")
        self.layout()

    def layout(self):
        query = self.search.get().strip().casefold()
        for row in self.rows:
            row.pack_forget()
        for row in self.rows:
            if query in row.name.casefold():
                row.pack(fill="x")
        self.canvas.yview_moveto(0)

    def move(self, row, delta):
        index = self.rows.index(row)
        dest = index + delta
        if 0 <= dest < len(self.rows):
            self.rows.insert(dest, self.rows.pop(index))
            self.search.set("")
            self.update_idletasks()
            height = self.table.winfo_height()
            if height > 302:
                self.canvas.yview_moveto(max(0, row.winfo_y()-110) / height)

    def disable_all(self):
        for row in self.rows:
            if row.enabled:
                row.flip()

    def apply(self):
        stack = []
        for row in self.rows:
            try:
                item = row.read()
                if item.active and item.name not in self.available:
                    raise ValueError(f"未找到 {item.name}，请关闭此项或刷新。")
            except ValueError as error:
                self.notice.configure(text=str(error))
                self.search.set(row.name)
                row.entry.focus_set()
                return
            if item.enabled or item.triggers or item.weight != 1 or item.name in self.original:
                stack.append(item)
        if self.save(loras.SETTINGS, loras.encode(stack)):
            self.callback(tuple(stack))
            self.destroy()
