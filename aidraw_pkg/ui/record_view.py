import tkinter as tk
from tkinter import ttk

from PIL import Image


def record_image_path(row, output):
    image = row.get("image") or {}
    filename = image.get("filename")
    if not filename:
        return None
    try:
        path = (output.parent / image.get("subfolder", "") / filename).resolve()
        if path.is_relative_to(output.resolve()) and path.is_file():
            return path
    except (OSError, ValueError, TypeError):
        pass
    return None


def load_record_image(row, output):
    path = record_image_path(row, output)
    if path is not None:
        try:
            with Image.open(path) as source:
                return source.copy()
        except (OSError, ValueError):
            pass
    return None


def select_to_copy(widget):
    def copy_selection(_):
        if widget.tag_ranges("sel"):
            widget.clipboard_clear()
            widget.clipboard_append(widget.get("sel.first", "sel.last"))
        return "break"

    widget.bind("<<Copy>>", copy_selection)


class RecordPanel(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=(10, 4, 0, 0))
        ttk.Label(self, text="生成提示词").pack(anchor="w")
        self.details = ttk.Label(self, wraplength=240, style="Muted.TLabel")
        self.details.pack(anchor="w", pady=(4, 10))
        area = ttk.Frame(self)
        area.pack(fill="both", expand=True)
        self.text = tk.Text(area, width=29, height=4, wrap="word", state="disabled",
                            padx=11, pady=10, spacing1=3, spacing3=4, relief="flat",
                            bg="#1b1e23", fg="#e4e8ee", selectbackground="#354b68",
                            selectforeground="#f7f9fc", font=("Microsoft YaHei UI", 10),
                            highlightthickness=1, highlightbackground="#30353d",
                            highlightcolor="#537ba9", exportselection=False)
        scroll = ttk.Scrollbar(area, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        select_to_copy(self.text)
        self.show(None)

    def show(self, row):
        if row is None:
            detail, prompt = "", "选择历史记录后，可在这里查看生成提示词。"
        else:
            date = (row.get("time") or "").replace("T", " ")[:19]
            width, height = row.get("width"), row.get("height")
            size = f"{width} × {height}" if width and height else ""
            detail = "  ·  ".join(part for part in (date, size) if part)
            flags = [f"种子 {row['seed']}"] if "seed" in row else []
            active = sum(1 for item in row.get("loras", ()) if item.get("enabled") and item.get("weight"))
            if active:
                flags.append(f"LoRA × {active}")
            if row.get("cards"):
                flags.append("随机抽卡")
            if flags:
                detail += "\n" + " · ".join(flags)
            prompt = row.get("prompt") or ""
        self.details.configure(text=detail)
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", prompt)
        self.text.configure(state="disabled")
        self.text.yview_moveto(0)
