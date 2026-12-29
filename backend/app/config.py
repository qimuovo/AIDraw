import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
DATA = Path(os.getenv("AIDRAW_DATA", ROOT / "data")).resolve()
OUTPUT = Path(
    os.getenv("AIDRAW_OUTPUT", r"E:\Comfy-Desktop\ComfyUI-Shared\output\AIDraw")
).resolve()
UPLOAD = DATA / "uploads"
THUMB = DATA / "thumbnails"
for folder in (UPLOAD, THUMB):
    folder.mkdir(parents=True, exist_ok=True)
WORKFLOWS = Path(__file__).with_name("workflows")
OLLAMA = "http://127.0.0.1:11434"
COMFY = "http://127.0.0.1:8188"
MODEL = os.getenv("AIDRAW_MODEL", "igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M")
