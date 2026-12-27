import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from aidraw_pkg.pose import Pose, PRESETS
from aidraw_pkg.services import generation as gen
from aidraw_pkg.services.workflows import MAX_REFERENCES, edit_graph


class ReferencesTest(unittest.TestCase):
    def test_graph_order_and_masks(self):
        for count in (1, 2, MAX_REFERENCES):
            names = [f"{i}.png" for i in range(count)]
            graph, _ = edit_graph("test", 1, None, names)
            self.assertEqual(graph["6"]["inputs"]["image"], ["1", 0])
            inputs = graph["5"]["inputs"]
            for i, name in enumerate(names, 1):
                rgba = graph[inputs[f"images.image_{i}"][0]]["inputs"]
                loader = rgba["image"][0]
                self.assertEqual(rgba["alpha"], [loader, 1])
                self.assertEqual(graph[loader]["inputs"]["image"], name)
            self.assertNotIn(f"images.image_{count+1}", inputs)

    def test_limits(self):
        for names in ([], ["a"] * (MAX_REFERENCES + 1)):
            with self.assertRaises(ValueError):
                edit_graph("test", 1, None, names)

    def test_presets(self):
        self.assertEqual(len(PRESETS), 6)
        for name, points in PRESETS.items():
            self.assertEqual(len(points), 18)
            self.assertFalse(Pose(name, points).modified)
            self.assertTrue(Pose(name, points).render().getbbox())

    def test_optional_pose_and_repeated_jobs(self):
        pose = Pose("挥手", PRESETS["挥手"])
        images = (Path("a"), Path("b"))
        for paths, choice in ((images, pose), (images, None), ((), pose)):
            job = gen.Generation("test", None, 2, "raw", references=paths, pose=choice)
            with patch.multiple(gen, snapshot=tuple, upload_reference=unittest.mock.DEFAULT,
                                upload_image=unittest.mock.DEFAULT, request=unittest.mock.DEFAULT,
                                wait_for_image=unittest.mock.DEFAULT, append_record=unittest.mock.DEFAULT) as api:
                api["upload_reference"].side_effect = str
                api["upload_image"].return_value = "pose.png"
                api["wait_for_image"].return_value = {}
                self.assertEqual(gen.generate(job, Event(), lambda *_: None), 2)
                self.assertEqual(api["upload_reference"].call_count, len(paths))
                self.assertEqual(api["upload_image"].call_count, int(bool(choice)))
                record = api["append_record"].call_args.args[0]
                if choice:
                    self.assertIn(f"图{len(paths)+1}", record["prompt"])
                    self.assertEqual(record["base_prompt"], "test")
                else:
                    self.assertEqual(record["prompt"], "test")
                    self.assertNotIn("pose", record)
