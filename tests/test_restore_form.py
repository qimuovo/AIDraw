import tkinter as tk
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from aidraw_pkg.ui.main_window import App
from aidraw_pkg.services.loras import Lora, encode
from aidraw_pkg.pose import PRESETS, Pose
from aidraw_pkg.services.ollama import MODE_NAMES
from aidraw_pkg.storage import assets


class RestoreFormTest(unittest.TestCase):
    def test_fill_then_edit(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        with patch("aidraw_pkg.ui.gallery.records", return_value=[]), \
                patch("aidraw_pkg.ui.controls.saved_stack", return_value=()):
            app = App(root)
        form = app.controls
        stack = (Lora("demo.safetensors", 0.5, True, "ink"),)
        form.set_loras(stack)
        with TemporaryDirectory() as tmp, patch.object(assets, "ASSETS", Path(tmp)):
            src = Path(tmp) / "src.png"
            Image.new("RGB", (64, 64), "orange").save(src)
            key = assets.store(src.read_bytes()).name
            pose = Pose("站立", PRESETS["站立"])
            row = dict(prompt="blue\n"+pose.instruction(2), base_prompt="blue", seed=0,
                       assets=[key], reference_names=["original.png"], requested_size=None,
                       pose=dict(name=pose.name, points=pose.points),
                       rewrite_request="color")
            with patch.object(app, "start") as start:
                app.gallery.add_image(row)
                app.gallery.actions[0].invoke()
                start.assert_not_called()
                self.assertIsNone(app.worker)
                self.assertEqual(form.keywords.get("1.0", "end-1c"), "blue")
                job = form.job()
                self.assertEqual((job.seed, job.limit, job.mode), (0, 1, "raw"))
                self.assertEqual(job.names, ("original.png",))
                self.assertEqual(job.pose, pose)
                self.assertEqual(job.loras, ())
                self.assertIsNone(job.size)
                form.keywords.insert("end", " sky")
                form.seed.set("")
                self.assertEqual(form.job().keywords, "blue sky")
                self.assertIsNone(form.job().seed)
                form.mode.set(MODE_NAMES["rewrite"])
                self.assertEqual(form.job().rewrite_request, "color")
                app.gallery.actions[1].invoke()
                start.assert_called_once()
                self.assertEqual(start.call_args.args[0].final_prompt, row["prompt"])
                start.reset_mock()
                app.gallery.add_image(dict(prompt="tree", seed=12, width=1376, height=768))
                app.gallery.actions[0].invoke()
                start.assert_not_called()
                job = form.job()
                self.assertEqual((job.keywords, job.size, job.seed), ("tree", (1376, 768), 12))
                self.assertFalse(job.references or job.pose or job.loras)
                app.gallery.add_image(dict(prompt="ink, tree", base_prompt="tree", seed=1,
                                           width=512, height=512, loras=encode(stack)))
                app.gallery.actions[0].invoke()
                start.assert_not_called()
                self.assertEqual(form.job().loras, stack)
                self.assertEqual(form.job().keywords, "tree")
