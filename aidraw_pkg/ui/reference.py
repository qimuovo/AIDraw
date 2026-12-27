from pathlib import Path
from tkinter import filedialog, ttk

from PIL import Image, ImageOps, ImageTk

from ..config import OUTPUT
from .record_view import record_image_path


class ReferencePicker(ttk.Frame):
    def __init__(self, parent, selected_record, status):
        super().__init__(parent)
        self.selected_record = selected_record
        self.status = status
        self.path = None
        self.photo = None
        ttk.Label(self, text="参考图").pack(anchor="w")
        buttons = ttk.Frame(self)
        buttons.pack(fill="x", pady=(4, 5))
        ttk.Button(buttons, text="使用选中历史图", style="Glass.TButton",
                   command=self.from_history).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="上传图片", style="Glass.TButton",
                   command=self.from_file).pack(side="left")
        row = ttk.Frame(self)
        row.pack(fill="x", pady=(0, 9))
        self.thumbnail = ttk.Label(row)
        self.thumbnail.pack(side="left", padx=(0, 6))
        self.caption = ttk.Label(row, text="尚未选择图片", style="Muted.TLabel", wraplength=235)
        self.caption.pack(side="left", fill="x", expand=True)

    def from_history(self):
        row = self.selected_record()
        path = record_image_path(row, OUTPUT) if row else None
        if path is None:
            self.status("请先在生成历史中选择一张仍可打开的图片。")
            return
        self.set_path(path)

    def from_file(self):
        selected = filedialog.askopenfilename(
            parent=self, title="选择参考图",
            filetypes=[("图片", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"), ("所有文件", "*.*")],
        )
        if selected:
            self.set_path(Path(selected))

    def set_path(self, path):
        try:
            with Image.open(path) as source:
                preview = ImageOps.exif_transpose(source)
                dimensions = f"{preview.width} × {preview.height}"
                preview.thumbnail((62, 49), Image.Resampling.LANCZOS)
                self.photo = ImageTk.PhotoImage(preview)
        except (OSError, ValueError) as error:
            self.status(f"无法打开参考图：{error}")
            return
        self.path = path
        self.thumbnail.configure(image=self.photo)
        self.caption.configure(text=f"{path.name}\n{dimensions}")
        self.status("参考图已选定")
