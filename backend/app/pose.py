"""Pose coordinates on a 360 × 540 artboard, in OpenPose body order."""

from dataclasses import dataclass

from PIL import Image, ImageDraw

WIDTH, HEIGHT = 360, 540
FACE = ((180, 65), (168, 54), (192, 54), (152, 62), (208, 62))
ARMS = (
    (180, 116),
    (123, 126),
    (109, 211),
    (103, 286),
    (237, 126),
    (251, 211),
    (257, 286),
)
LEGS = ((144, 270), (139, 385), (126, 499), (216, 270), (221, 385), (234, 499))


def body(arms=ARMS, legs=LEGS, face=FACE):
    return (face[0], *arms, *legs, *face[1:])


PRESETS = {
    "站立": body(),
    "挥手": body((*ARMS[:5], (302, 161), (310, 55))),
    "叉腰": body(
        (ARMS[0], ARMS[1], (79, 202), (141, 241), ARMS[4], (281, 202), (219, 241))
    ),
    "坐姿": body(
        (
            (155, 137),
            (107, 147),
            (118, 230),
            (187, 300),
            (201, 147),
            (227, 226),
            (270, 285),
        ),
        ((113, 303), (212, 321), (195, 452), (174, 299), (281, 302), (304, 430)),
        tuple((x - 25, y + 21) for x, y in FACE),
    ),
    "跳跃": body(
        ((180, 132), (138, 146), (83, 94), (50, 24), (222, 146), (277, 94), (310, 24)),
        ((151, 269), (114, 350), (156, 426), (209, 269), (246, 350), (204, 426)),
    ),
    "回眸": body(
        (
            (169, 117),
            (205, 126),
            (218, 210),
            (195, 281),
            (143, 134),
            (127, 214),
            (139, 287),
        ),
        ((221, 269), (229, 380), (244, 494), (158, 268), (159, 388), (134, 481)),
        ((140, 69), (151, 55), (136, 56), (183, 61), (135, 65)),
    ),
}
BONES = (
    (1, 2),
    (1, 5),
    (2, 3),
    (3, 4),
    (5, 6),
    (6, 7),
    (1, 8),
    (8, 9),
    (9, 10),
    (1, 11),
    (11, 12),
    (12, 13),
    (1, 0),
    (0, 14),
    (14, 16),
    (0, 15),
    (15, 17),
)
COLORS = (
    "#ff3030",
    "#ff5500",
    "#ffaa00",
    "#ffee00",
    "#aaff00",
    "#55ff00",
    "#00ee42",
    "#00ff88",
    "#00ffcc",
    "#00eeff",
    "#00aaff",
    "#0066ff",
    "#3333ff",
    "#7744ff",
    "#bb33ff",
    "#ff00ee",
    "#ff0099",
    "#ff0055",
)


@dataclass(frozen=True)
class Pose:
    name: str
    points: tuple[tuple[int, int], ...]

    @property
    def modified(self):
        return self.points != PRESETS[self.name]

    def instruction(self, index):
        action = (
            f"以{self.name}为基础，按图中关节位置调整动作"
            if self.modified
            else self.name
        )
        subject = "让图1中的人物" if index > 1 else "根据文字描述生成人物，"
        return (
            f"图{index}是姿势示意图，仅参考人体姿态。{subject}{action}，"
            "遵循示意图的头部朝向、四肢位置和弯曲角度。不要画出骨架、彩线或关节点。"
        )

    def render(self):
        image = Image.new("RGB", (WIDTH * 3, HEIGHT * 3))
        draw = ImageDraw.Draw(image)
        points = [(3 * x, 3 * y) for x, y in self.points]
        for color, (a, b) in zip(COLORS, BONES):
            draw.line((points[a], points[b]), fill=color, width=17 if a < 14 else 11)
        for color, point in zip(COLORS, points):
            draw.circle(point, 12, fill=color)
        return image.resize((832, 1248), Image.Resampling.LANCZOS)
