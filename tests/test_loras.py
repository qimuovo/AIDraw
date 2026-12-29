import json
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import DEFAULT, patch

from aidraw_pkg.services import generation, loras
from aidraw_pkg.services.loras import Lora
from aidraw_pkg.services.replay import restore
from aidraw_pkg.services.workflows import text_graph


STACK = (
    Lora("film.safetensors", 0.65, True, "film, warm light"),
    Lora("portrait.safetensors", 0.9, False, "portrait"),
    Lora("zero.safetensors", 0, True, "zero"),
    Lora("styles/ink.safetensors", -0.25, True, "INK，film"),
)


class LoraTest(unittest.TestCase):
    def test_chain(self):
        graph, _ = text_graph("sunset", 123, (512, 512), STACK)
        last = graph[graph["7"]["inputs"]["model"][0]]
        first = graph[last["inputs"]["model"][0]]
        self.assertEqual(last["inputs"]["lora_name"], STACK[-1].name)
        self.assertEqual(last["inputs"]["strength_model"], -0.25)
        self.assertEqual(first["inputs"], dict(model=["1", 0], strength_model=0.65,
                                              lora_name=STACK[0].name))
        self.assertEqual(graph["4"]["inputs"]["clip"], ["2", 0])
        self.assertEqual(text_graph("sunset", 123, (512, 512), STACK[1:3]),
                         text_graph("sunset", 123, (512, 512)))

    def test_triggers_after_rewrite(self):
        job = generation.Generation("forest", (512, 512), 1, "light", loras=STACK)
        with patch.multiple(generation, new_prompt=DEFAULT, ensure_thinking=DEFAULT,
                            prompt_context=DEFAULT) as api:
            api["new_prompt"].return_value = "Film still, forest"
            api["prompt_context"].return_value = [], set()
            result = list(generation.prompts(job, Event(), lambda *_: None))
            self.assertEqual(result, [("warm light, INK, Film still, forest", "Film still, forest", ())])
        self.assertEqual(loras.with_triggers("filmstrip", STACK[:1]), "film, warm light, filmstrip")

    def test_replay_and_repeat(self):
        job = generation.Generation("forest", (512, 512), 1, "raw", loras=STACK)
        with patch.multiple(generation, verify=DEFAULT, request=DEFAULT, wait_for_image=DEFAULT,
                            append_record=DEFAULT) as api:
            api["wait_for_image"].return_value = {}
            api["request"].return_value = {"prompt_id": "test"}
            generation.generate(job, Event(), lambda *_: None)
            row = json.loads(json.dumps(api["append_record"].call_args.args[0]))
            self.assertEqual(row["base_prompt"], "forest")
            for fixed in (True, False):
                restored = restore(row, fixed, None)
                self.assertEqual(restored.loras, STACK)
                self.assertEqual(restored.final_prompt, "film, warm light, INK, forest")
                self.assertEqual(list(generation.prompts(restored, Event(), None)),
                                 [(row["prompt"], "forest", ())])
            del row["loras"]
            self.assertEqual(restore(row, True, None).loras, ())

    def test_scan_offline(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(loras, "DIRECTORY", Path(tmp)), \
                patch.object(loras, "request", side_effect=RuntimeError):
            folder = Path(tmp) / "styles"
            folder.mkdir()
            for name in ("ink.safetensors", "not-a-model.txt", loras.EDIT_ADAPTER):
                (folder / name).touch()
            self.assertEqual(loras.scan(), ([str(Path("styles") / "ink.safetensors")], False))

    def test_missing_and_invalid(self):
        with patch.object(loras, "scan", return_value=([], True)):
            loras.verify(STACK[1:3])
            with self.assertRaisesRegex(ValueError, "film.safetensors"):
                loras.verify(STACK)
        for value in (float("nan"), float("inf"), -101):
            with self.assertRaises(ValueError):
                Lora("test", value)
