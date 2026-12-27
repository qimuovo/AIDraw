from tkinter import ttk

from .glass_style import install_glass_buttons

BG, PANEL, INK = "#101113", "#1b1e23", "#e4e8ee"
EDGE, MUTED, ACCENT = "#30353d", "#9ca7b5", "#537ba9"


def install(root):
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
