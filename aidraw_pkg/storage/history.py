import json
import re
from collections import deque
from ..config import ROOT

HISTORY = ROOT / "history.jsonl"


def prompt_key(text):
    return re.sub(r"[^\w]+", "", text.casefold())


def keyword_key(text):
    return " ".join(text.casefold().split())


def records():
    if not HISTORY.exists():
        return
    with HISTORY.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                row = json.loads(line)
                if isinstance(row, dict) and isinstance(row.get("prompt"), str):
                    yield row
            except ValueError:
                continue


def prompt_context(keywords):
    group = keyword_key(keywords)
    recent, used = deque(maxlen=2), set()
    for row in records():
        text = row["prompt"]
        used.add(prompt_key(text))
        if row.get("base_prompt"):
            text = row["base_prompt"]
            used.add(prompt_key(text))
        if keyword_key(row.get("keywords") or "") == group:
            recent.append(text)
    return recent, used


def append_record(record):
    with HISTORY.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
