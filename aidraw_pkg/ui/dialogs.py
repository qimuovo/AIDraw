import tkinter as tk
from tkinter import messagebox, ttk

from ..storage.assets import save_json
from .theme import BG, INK, PANEL


class Dialog(tk.Toplevel):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.withdraw()
        self.owner = parent.winfo_toplevel()
        self.transient(self.owner)
        self.configure(bg=BG, padx=18, pady=16)
        self.title(f"{title} · AIDraw")
        self.resizable(False, False)
        self.bind("<Escape>", lambda _: self.destroy())

    def present(self):
        self.update_idletasks()
        x = self.owner.winfo_rootx() + (self.owner.winfo_width() - self.winfo_reqwidth()) // 2
        y = self.owner.winfo_rooty() + (self.owner.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.deiconify()
        self.grab_set()

    def save(self, path, data):
        try:
            save_json(path, data)
            return True
        except OSError as exc:
            messagebox.showerror("无法保存", str(exc), parent=self)
            return False


def button(parent, label, action, accent=False, side="left"):
    style = "GlassAccent.TButton" if accent else "Glass.TButton"
    widget = ttk.Button(parent, text=label, command=action, style=style)
    widget.pack(side=side, padx=3)
    return widget


def field(parent, height=5):
    return tk.Text(parent, width=50, height=height, bg=PANEL, fg=INK, insertbackground=INK,
                   selectbackground="#354b68", relief="flat", padx=10, pady=9,
                   wrap="word", font=("Microsoft YaHei UI", 10))
