import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from ..services.creative import DECK, EXAMPLES, FIELD, OPTIONS, TEMPLATES, choices, draw, load
from .dialogs import Dialog, button, field


class Templates(Dialog):
    def __init__(self, parent, target):
        super().__init__(parent, "提示词模板")
        self.target = target
        self.items = load(TEMPLATES, EXAMPLES.copy())
        self.name = ttk.Combobox(self, values=list(self.items))
        self.name.pack(fill="x")
        self.name.bind("<<ComboboxSelected>>", self.select)
        ttk.Label(self, text="选择已有模板，或输入新名称保存。用 {主体}、{场景} 等设置变量。",
                  style="Muted.TLabel").pack(anchor="w", pady=10)
        self.body = field(self, 8)
        self.body.pack(fill="both")
        self.current()
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(14, 0))
        button(bar, "读取输入框", self.current)
        button(bar, "保存", self.persist)
        button(bar, "删除", self.remove)
        button(bar, "替换输入", lambda: self.apply(False), True, "right")
        button(bar, "追加", lambda: self.apply(True), side="right")
        self.present()

    def set_text(self, text):
        self.body.delete("1.0", "end")
        self.body.insert("1.0", text)

    def select(self, _):
        self.set_text(self.items[self.name.get()])

    def current(self):
        self.set_text(self.target.get("1.0", "end-1c"))

    def persist(self):
        name = self.name.get().strip()
        text = self.body.get("1.0", "end-1c").strip()
        if not name or not text:
            messagebox.showinfo("模板", "请填写模板名称和内容。", parent=self)
            return
        if name in self.items and not messagebox.askyesno("模板", f"覆盖「{name}」？", parent=self):
            return
        self.update_items({**self.items, name: text}, name)

    def remove(self):
        name = self.name.get()
        if name in self.items and messagebox.askyesno("模板", f"删除「{name}」？", parent=self):
            self.update_items({k: v for k, v in self.items.items() if k != name}, "")

    def update_items(self, items, name):
        if self.save(TEMPLATES, items):
            self.items = items
            self.name.configure(values=list(items))
            self.name.set(name)

    def apply(self, append):
        text = self.body.get("1.0", "end-1c").strip()
        if not text:
            return
        fields = {}
        for key in dict.fromkeys(FIELD.findall(text)):
            value = simpledialog.askstring("填写模板", key, parent=self)
            self.grab_set()
            if not value or not value.strip():
                return
            fields[key] = value.strip()
        if not append:
            self.target.delete("1.0", "end")
        elif self.target.get("1.0", "end-1c").strip():
            self.target.insert("end", "\n")
        self.target.insert("end", FIELD.sub(lambda m: fields[m[1]], text))
        self.destroy()


class Cards(Dialog):
    def __init__(self, parent, callback):
        super().__init__(parent, "随机抽卡")
        self.callback = callback
        self.rows = {}
        self.picks = ()
        saved = load(DECK, {})
        ttk.Label(self, text="每张图重新抽取 · 用顿号分隔词条，固定时取第一项",
                  style="Muted.TLabel").pack(anchor="w", pady=(0, 10))
        for name, default in OPTIONS.items():
            mode, words = saved.get(name, ("随机" if name in ("场景", "光影") else "关闭", default))
            row = ttk.Frame(self)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=name, width=6).pack(side="left")
            picker = ttk.Combobox(row, width=6, state="readonly", values=("随机", "固定", "关闭"))
            picker.set(mode)
            picker.pack(side="left", padx=(0, 10))
            entry = ttk.Entry(row, width=48)
            entry.insert(0, words)
            entry.pack(side="left")
            self.rows[name] = (picker, entry)
        self.preview = ttk.Label(self, wraplength=510, style="Muted.TLabel")
        self.preview.pack(anchor="w", pady=12)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        button(bar, "试抽一次", self.sample)
        button(bar, "关闭抽卡", lambda: self.commit(False), side="right")
        button(bar, "启用抽卡", lambda: self.commit(True), True, "right")
        self.sample()
        self.present()

    def data(self):
        return {k: (mode.get(), entry.get()) for k, (mode, entry) in self.rows.items()}

    def sample(self):
        try:
            deck = choices(self.data())
        except ValueError as exc:
            self.preview.configure(text=str(exc))
            return ()
        self.picks = draw(deck, self.picks)
        self.preview.configure(text="  ·  ".join(self.picks) or "请至少开启一项。")
        return deck

    def commit(self, enabled):
        deck = self.sample() if enabled else ()
        if enabled and not deck:
            return
        if self.save(DECK, self.data()):
            self.callback(deck)
            self.destroy()
