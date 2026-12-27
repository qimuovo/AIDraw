from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = Path(__file__).resolve().with_name("workflows")
OUTPUT = Path(r"E:\Comfy-Desktop\ComfyUI-Shared\output\AIDraw")
OLLAMA = "http://127.0.0.1:11434"
COMFY = "http://127.0.0.1:8188"
MODEL = "igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M"
