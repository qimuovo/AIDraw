import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import DEFAULT, patch

from aidraw_pkg.pose import Pose, PRESETS
from aidraw_pkg.services import generation as gen
from aidraw_pkg.services.creative import FIELD, choices, combine, draw
from aidraw_pkg.services.replay import restore
from aidraw_pkg.storage import assets


class CreativeTest(unittest.TestCase):
    def test_deck(self):
        deck = choices({"场景": ("随机", "海边、海边，天台"),
                        "动作": ("固定", "挥手,回眸"), "服装": ("关闭", "")})
        first = draw(deck)
        next_pick = draw(deck, first)
        self.assertNotEqual(first, next_pick)
        self.assertEqual(next_pick[1], "挥手")
        self.assertIn("动作为挥手", combine("肖像", deck, next_pick))
        with self.assertRaises(ValueError):
            choices({"场景": ("随机", "、、")})

    def test_fields(self):
        self.assertEqual(FIELD.findall("{主体}走在{场景}"), ["主体", "场景"])

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(assets, "ASSETS", Path(tmp)/"cache"):
            original = Path(tmp)/"test.png"
            original.write_bytes(b"initial")
            pose = Pose("站立", PRESETS["站立"])
            job = gen.Generation("test", None, 1, "raw", references=(original,), pose=pose,
                                 deck=choices({"场景": ("随机", "街道、海边")}))
            with patch.multiple(gen, upload_reference=DEFAULT, upload_image=DEFAULT, request=DEFAULT,
                                wait_for_image=DEFAULT, append_record=DEFAULT) as api:
                api["wait_for_image"].return_value = {}
                gen.generate(job, Event(), lambda *_: None)
                original.write_bytes(b"changed")
                row = api["append_record"].call_args.args[0]
                repeat = restore(row, True, None)
                self.assertEqual(repeat.references[0].read_bytes(), b"initial")
                self.assertEqual(repeat.seed, row["seed"])
                self.assertEqual(repeat.pose, pose)
                self.assertIsNone(restore(row, False, None).seed)
                gen.generate(repeat, Event(), lambda *_: None)
                copy = api["append_record"].call_args.args[0]
                self.assertEqual(copy["prompt"], row["prompt"])
                self.assertEqual(copy["assets"], row["assets"])
                self.assertEqual(copy["reference_names"], ["test.png"])
                self.assertEqual(copy["seed"], row["seed"])

    def test_legacy_text(self):
        job = restore(dict(prompt="test", seed=0, width=1024, height=1024), True, None)
        self.assertEqual(job.seed, 0)
        self.assertEqual(job.limit, 1)
        self.assertEqual(job.size, (1024, 1024))
