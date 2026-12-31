import re
from collections import deque

from sqlalchemy import select

from ..database import engine, gens


def prompt_key(text):
    return re.sub(r"[^\w]+", "", text.casefold())


def keyword_key(text):
    return " ".join(text.casefold().split())


def prompt_context(keywords):
    group = keyword_key(keywords)
    recent, used = deque(maxlen=2), set()
    with engine.connect() as c:
        for k, p, b in c.execute(
            select(gens.c.keywords, gens.c.prompt, gens.c.base_prompt)
            .where(gens.c.kind != "upscale")
            .order_by(gens.c.id)
        ):
            used.update([prompt_key(p), prompt_key(b or p)])
            if keyword_key(k or "") == group:
                recent.append(b or p)
    return recent, used
