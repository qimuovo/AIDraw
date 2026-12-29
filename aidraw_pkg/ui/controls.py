import tkinter as tk
from tkinter import ttk

from ..services.generation import Generation
from ..services.loras import saved_stack
from ..services.ollama import MODE_NAMES
from .creative import Cards, Templates
from .lora_manager import LoraManager
from .record_view import select_to_copy
from .reference import ReferencePicker

AUTO = "按图 1 比例 · 约 1 MP"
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


def text_box(parent, height):
    widget = tk.Text(parent, height=height, width=36, wrap="word", padx=8, pady=6,
                     relief="flat", bg="#1b1e23", fg="#e4e8ee", insertbackground="#e4e8ee",
                     selectbackground="#354b68", selectforeground="#e4e8ee",
                     highlightthickness=1, highlightbackground="#30353d",
                     highlightcolor="#537ba9", font=("Microsoft YaHei UI", 10))
    widget.pack(fill="both", expand=height <= 1, pady=(3, 7))
    return widget


class Controls(ttk.Frame):
    def __init__(self, parent, selected_record, status, start, stop, open_output):
        super().__init__(parent, padding=(0, 0, 16, 0))
        self.status = status
        self.deck = ()
        self.kind = "文生图"
        self.mode = tk.StringVar(value=MODE_NAMES["light"])
        self.size = tk.StringVar(value="横图 · 2560 × 1440（2K）")
        self.limit = tk.StringVar(value="0")
        self.seed = tk.StringVar()
        self.sizes = SIZES.copy()
        self.saved_size = self.size.get()
        methods = ttk.Frame(self)
        methods.pack(fill="x", pady=(0, 7))
        self.kind_buttons = {}
        for kind in ("文生图", "图生图"):
            button = ttk.Button(methods, text=kind, width=7,
                                style="GlassAccent.TButton" if kind == self.kind else "Glass.TButton",
                                command=lambda target=kind: self.switch_kind(target))
            button.pack(side="left", padx=(0, 6))
            self.kind_buttons[kind] = button
        self.lora_button = ttk.Button(methods, command=lambda: self.launch(LoraManager, self.loras, self.set_loras))
        self.lora_button.pack(side="right")
        try:
            self.set_loras(saved_stack())
        except (OSError, TypeError, ValueError) as error:
            self.set_loras(())
            status(f"LoRA 配置读取失败 · {error}")
        self.source = ReferencePicker(self, selected_record, status)
        self.tools = ttk.Frame(self)
        self.tools.pack(fill="x")
        self.prompt_label = ttk.Label(self.tools, text="提示词")
        self.prompt_label.pack(side="left")
        self.cards = ttk.Button(self.tools, text="随机抽卡", style="Glass.TButton",
                                command=lambda: self.launch(Cards, self.set_cards))
        self.cards.pack(side="right")
        ttk.Button(self.tools, text="模板", width=5, style="Glass.TButton",
                   command=lambda: self.launch(Templates, self.keywords)).pack(side="right", padx=5)
        self.keywords = text_box(self, 4)
        ttk.Label(self, text="提示词处理").pack(anchor="w")
        ttk.Combobox(self, textvariable=self.mode, values=tuple(MODE_KEYS),
                     state="readonly").pack(fill="x", pady=(3, 7))
        self.rewrite_panel = ttk.Frame(self)
        ttk.Label(self.rewrite_panel, text="改写要求（必填）").pack(anchor="w")
        self.rewrite_text = text_box(self.rewrite_panel, 2)
        self.size_label = ttk.Label(self, text="输出尺寸")
        self.size_label.pack(anchor="w")
        self.size_picker = ttk.Combobox(self, textvariable=self.size, values=tuple(self.sizes), state="readonly")
        self.size_picker.pack(fill="x", pady=(3, 7))
        self.mode.trace_add("write", self.update_rewrite)
        row = ttk.Frame(self)
        row.pack(fill="x", pady=(2, 4))
        ttk.Label(row, text="张数 (0 连续)").pack(side="left")
        ttk.Entry(row, textvariable=self.limit, width=4).pack(side="left", padx=(5, 10))
        ttk.Label(row, text="首张种子").pack(side="left")
        ttk.Entry(row, textvariable=self.seed, width=18).pack(side="left", fill="x", expand=True, padx=(5, 0))
        buttons = ttk.Frame(self)
        buttons.pack(fill="x", pady=(6, 10))
        self.start_button = ttk.Button(buttons, text="开始生图", style="GlassAccent.TButton", command=start)
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(buttons, text="停止循环", style="Glass.TButton", command=stop, state="disabled")
        self.stop_button.pack(side="left", padx=6)
        ttk.Button(buttons, text="输出目录", style="Glass.TButton", command=open_output).pack(side="left")
        ttk.Label(self, text="本轮提示词 JSON").pack(anchor="w")
        self.prompt_view = text_box(self, 1)
        self.prompt_view.configure(state="disabled")
        select_to_copy(self.prompt_view)

    def launch(self, dialog, *args):
        try:
            dialog(self, *args)
        except (ValueError, OSError) as error:
            self.status(f"无法打开工具 · {error}")

    def set_loras(self, stack):
        self.loras = stack
        active = sum(item.active for item in stack)
        self.lora_button.configure(text=f"LoRA · {active}" if active else "LoRA 管理",
                                   style="GlassAccent.TButton" if active else "Glass.TButton")

    def set_cards(self, deck):
        self.deck = deck
        self.cards.configure(text=f"抽卡 · {len(deck)} 项" if deck else "随机抽卡",
                             style="GlassAccent.TButton" if deck else "Glass.TButton")

    def switch_kind(self, kind):
        if kind == self.kind:
            return
        self.kind_buttons[self.kind].configure(style="Glass.TButton")
        self.kind = kind
        self.kind_buttons[kind].configure(style="GlassAccent.TButton")
        if kind == "图生图":
            self.lora_button.pack_forget()
            self.keywords.configure(height=2 if self.rewrite_panel.winfo_manager() else 3)
            self.saved_size = self.size.get()
            self.source.pack(fill="x", before=self.tools)
            self.prompt_label.configure(text="编辑指令")
            self.size_picker.configure(values=(AUTO, *self.sizes))
            self.size.set(AUTO)
        else:
            self.lora_button.pack(side="right")
            self.keywords.configure(height=4)
            self.source.pack_forget()
            self.prompt_label.configure(text="提示词")
            self.size_picker.configure(values=tuple(self.sizes))
            self.size.set(self.saved_size)

    def update_rewrite(self, *_):
        if self.kind == "图生图":
            self.keywords.configure(height=2 if self.mode.get() == MODE_NAMES["rewrite"] else 3)
        if self.mode.get() == MODE_NAMES["rewrite"]:
            self.rewrite_panel.pack(fill="x", before=self.size_label)
        else:
            self.rewrite_panel.pack_forget()

    def fill(self, job, rewrite_request):
        editing = bool(job.references or job.pose)
        self.source.replace(job.references, job.names, job.pose)
        self.switch_kind("图生图" if editing else "文生图")
        self.sizes = SIZES.copy()
        label = AUTO
        if job.size:
            w, h = job.size
            label = next((k for k, v in SIZES.items() if v == job.size), f"历史尺寸 · {w} × {h}")
            self.sizes[label] = job.size
        self.size_picker.configure(values=(AUTO, *self.sizes) if editing else tuple(self.sizes))
        self.size.set(label)
        self.limit.set("1")
        self.seed.set(str(job.seed))
        self.mode.set(MODE_NAMES["raw"])
        self.set_cards(())
        if not editing:
            self.set_loras(job.loras)
        self.rewrite_text.delete("1.0", "end")
        self.rewrite_text.insert("1.0", rewrite_request or "")
        self.keywords.delete("1.0", "end")
        self.keywords.insert("1.0", job.base_prompt or job.final_prompt)
        self.keywords.focus_set()
        self.show_prompt("")

    def job(self):
        text = self.keywords.get("1.0", "end-1c")
        mode = MODE_KEYS[self.mode.get()]
        edit = self.kind == "图生图"
        references = self.source.paths if edit else ()
        pose = self.source.pose if edit else None
        instructions = self.rewrite_text.get("1.0", "end-1c").strip() if mode == "rewrite" else ""
        if edit and not references and not pose:
            raise ValueError("请添加参考图或选择姿势。")
        for index, path in enumerate(references, 1):
            if not path.is_file():
                raise ValueError(f"图 {index} 已不存在，请重新添加。")
        try:
            limit = int(self.limit.get())
            if limit < 0:
                raise ValueError
        except ValueError:
            raise ValueError("张数请填写 0 或正整数。") from None
        if not text.strip():
            self.keywords.focus_set()
            raise ValueError("请输入提示词或编辑指令。")
        if mode == "rewrite" and not instructions:
            self.rewrite_text.focus_set()
            raise ValueError("请输入改写要求，再开始生图。")
        value = self.seed.get().strip()
        if value and (not value.isdecimal() or len(value) > 20 or int(value) >= 2**64):
            raise ValueError("首张种子请填 0 至 18446744073709551615 的整数，留空随机。")
        return Generation(text, self.sizes.get(self.size.get()), limit, mode, instructions, references, pose,
                          deck=self.deck, loras=() if edit else self.loras,
                          seed=int(value) if value else None, names=self.source.names if edit else ())

    def show_prompt(self, value):
        self.prompt_view.configure(state="normal")
        self.prompt_view.delete("1.0", "end")
        self.prompt_view.insert("1.0", value)
        self.prompt_view.configure(state="disabled")

    def set_running(self, running):
        self.start_button.configure(state="disabled" if running else "normal")
        self.stop_button.configure(state="normal" if running else "disabled")
