import json
import random
import re

from ..storage.assets import PRIVATE

TEMPLATES = PRIVATE / "templates.json"
DECK = PRIVATE / "deck.json"
EXAMPLES = {
    "电影感人像": "{主体}，置身于{场景}，自然侧光，浅景深，电影胶片色调。",
    "旅行海报": "为{城市}绘制旅行海报，突出{地标}，丝网印刷质感，简洁配色。",
    "换装 · 双图": "让图 1 的人物穿上图 2 的服装，保留脸部、发型、姿态和背景。",
    "局部替换": "将{原物}替换为{新物}，匹配周围光影、材质和透视，其余部分保持不变。",
}
OPTIONS = {
    "服装": "白色亚麻衬衫、深蓝风衣、奶油色针织衫、复古牛仔外套、运动套装",
    "场景": "海边栈桥、雨后街角、林间小径、天台花园、复古咖啡馆、雪山湖畔",
    "动作": "回眸、挥手、坐在长椅上、迎风奔跑、双手插兜",
    "表情": "浅笑、若有所思、开怀大笑、惊喜、平静",
    "镜头": "广角远景、半身特写、低机位仰拍、侧面中景、俯拍全景",
    "光影": "落日逆光、清晨薄雾、柔和漫射光、树影斑驳、蓝调夜色",
}
FIELD = re.compile(r"\{([\w -]{1,32})\}")


def load(path, default):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else default


def choices(rows):
    result = []
    for name, (state, words) in rows.items():
        if state == "关闭":
            continue
        values = tuple(dict.fromkeys(v.strip() for v in re.split("[、,，]", words) if v.strip()))
        if not values:
            raise ValueError(f"请填写「{name}」的词条。")
        result.append((name, values[:1] if state == "固定" else values))
    return tuple(result)


def draw(deck, previous=()):
    picks = tuple(random.choice(values) for _, values in deck)
    if picks == previous:
        movable = [i for i, (_, values) in enumerate(deck) if len(values) > 1]
        if movable:
            i = random.choice(movable)
            alternatives = [v for v in deck[i][1] if v != picks[i]]
            picks = (*picks[:i], random.choice(alternatives), *picks[i+1:])
    return picks


def combine(text, deck, picks):
    if not picks:
        return text
    return text.rstrip() + "\n" + "，".join(
        f"{name}为{word}" for (name, _), word in zip(deck, picks, strict=True))
