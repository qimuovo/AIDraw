from functools import lru_cache
from tkinter import ttk

from PIL import Image, ImageDraw, ImageFilter, ImageTk


@lru_cache(maxsize=2)
def frost_texture(header):
    size = (320, 140 if header else 190)
    base = Image.new("RGB", size, "#151b25" if header else "#10141b")
    light = Image.new("RGBA", size)
    brush = ImageDraw.Draw(light)
    brush.ellipse((-100, -150, 185, 115), fill=(77, 121, 170, 65 if header else 36))
    brush.ellipse((147, 8, 409, 254), fill=(63, 100, 105, 47 if header else 24))
    brush.ellipse((65, -105, 307, 67), fill=(107, 122, 170, 35))
    base = Image.alpha_composite(base.convert("RGBA"), light.filter(ImageFilter.GaussianBlur(38))).convert("RGB")
    grain = Image.effect_noise(size, 24).convert("RGB")
    return Image.blend(base, grain, 0.027)


def paint_glass(canvas, width, height, *, header=False):
    if width < 4 or height < 4:
        return
    key = width, height, header
    if getattr(canvas, "_glass_key", None) != key:
        scale = 2
        w, h = width * scale, height * scale
        rounded = 15 * scale
        image = frost_texture(header).resize((w, h), Image.Resampling.BICUBIC).convert("RGBA")
        mask = Image.new("L", (w, h))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), rounded, fill=255)
        image.putalpha(mask)
        ImageDraw.Draw(image).rounded_rectangle(
            (1, 1, w - 2, h - 2), rounded, outline="#344050" if header else "#2a3441", width=2
        )
        image = image.resize((width, height), Image.Resampling.LANCZOS)
        canvas._glass_image = ImageTk.PhotoImage(image)
        canvas._glass_key = key
    canvas.create_image(0, 0, anchor="nw", image=canvas._glass_image, tags=("glass",))
    canvas.tag_lower("glass")


def button_skin(fill, outline):
    image = Image.new("RGB", (128, 64), "#101113")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 1, 127, 62), radius=17, fill=fill, outline=outline, width=2)
    return ImageTk.PhotoImage(image.resize((64, 32), Image.Resampling.BOX))


def install_glass_buttons(root, style):
    root._glass_buttons = []
    for name, palette in (
        ("Glass", [
            ("#222b37", "#384454"),
            ("#181c23", "#292e37"),
            ("#1f2630", "#40536a"),
            ("#2b3544", "#677e98"),
            ("#2a3543", "#43556a"),
        ]),
        ("GlassAccent", [
            ("#6384ad", "#56779d"),
            ("#222934", "#303b49"),
            ("#4f6f97", "#486488"),
            ("#749ac5", "#4d6889"),
            ("#7598bf", "#6181a6"),
        ]),
    ):
        normal, disabled, pressed, focus, active = (button_skin(*colors) for colors in palette)
        root._glass_buttons.extend((normal, disabled, pressed, focus, active))
        element = f"{name}.surface"
        style.element_create(element, "image", normal, ("disabled", disabled),
                             ("pressed", pressed), ("focus", focus), ("active", active),
                             border=(10, 9, 10, 9), sticky="nsew")
        key = name + ".TButton"
        style.layout(key, [(element, {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [
                ("Button.label", {"sticky": "nsew"})
            ]})
        ]})])
        style.configure(key, padding=(11, 2), background="#101113",
                        foreground="#101721" if name == "GlassAccent" else "#e4e8ee")
        style.map(key, foreground=[("disabled", "#778496")])
