"""Focused unit tests for ChibiPet Forge core modules."""

from __future__ import annotations

import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from chibi_pet import forge, memory, roaster, schema, sprites


class ChibiPetForgeTests(unittest.TestCase):
    def test_load_demo_character(self) -> None:
        root = Path(__file__).resolve().parent.parent
        c = schema.load_character(root / "examples" / "pixel_fox")
        self.assertEqual(c.id, "pixel_fox")
        self.assertEqual(c.display_name, "Kitsu")
        self.assertGreaterEqual(len(c.lore), 3)

    def test_shion_and_tenshi_packs(self) -> None:
        examples = Path(__file__).resolve().parent.parent / "examples"
        for name in ("shion", "tenshi"):
            with self.subTest(character=name):
                pet = schema.load_character(examples / name)
                self.assertEqual(pet.id, name)
                poses = set(schema.POSE_PRESETS["full"])
                if name == "shion":
                    poses.remove("pout")
                for pose in poses:
                    with Image.open(pet.frames_path / f"{pose}.png") as frame:
                        self.assertEqual(frame.size, (512, 512))
                        self.assertEqual(frame.mode, "RGBA")
                        self.assertIsNotNone(frame.getbbox())

    def test_memory_preserves_lore_on_clear(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "mem.json"
            mem = memory.PetMemory(p, default_lore=["Met in a late-night build."])
            mem.ensure_file()
            if os.name != "nt":
                self.assertEqual(oct(stat.S_IMODE(os.stat(p).st_mode)), "0o600")
            mem.record("Debugging tests", "Kitsu", "Almost green!")
            self.assertEqual(mem.stats()["recent_count"], 1)
            mem.clear()
            self.assertEqual(mem.stats()["recent_count"], 0)
            self.assertEqual(mem.stats()["lore_count"], 1)
            self.assertIn("late-night build", mem.build_prompt_block())

    def test_sprite_floodfill_and_normalize(self) -> None:
        im = Image.new("RGB", (600, 600), (255, 255, 255))
        for y in range(120, 500):
            for x in range(200, 400):
                im.putpixel((x, y), (40, 80, 160))
        cleaned = sprites.remove_white_bg_floodfill(im)
        norm = sprites.normalize_sprite(cleaned, target_height=428, foot_y=481)
        self.assertEqual(norm.size, (512, 512))
        self.assertEqual(norm.mode, "RGBA")
        self.assertEqual(norm.getpixel((10, 10))[3], 0)
        bbox = norm.getbbox()
        self.assertIsNotNone(bbox)
        self.assertAlmostEqual(bbox[3], 481, delta=2)

    def test_roast_parser_and_capturer_dispatch(self) -> None:
        res = roaster.parse_roast_response(
            '<think>plan</think>\n```json\n{"topic":"Fix CI","line":"Green!","state":"cheer","peer_line":"Nice!","peer_state":"happy","fx":"confetti"}\n```',
            peer_id="buddy",
        )
        self.assertEqual(res.state, "cheer")
        self.assertEqual(res.peer_id, "buddy")
        self.assertEqual(res.fx, "confetti")

        with mock.patch.object(sys, "platform", "win32"):
            self.assertIsInstance(roaster.create_screen_capturer(), roaster.QtScreenCapturer)
        with mock.patch.object(sys, "platform", "darwin"):
            self.assertIsInstance(roaster.create_screen_capturer(), roaster.MacOSScreenCapturer)
        with mock.patch.object(sys, "platform", "linux"), mock.patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}):
            self.assertIsInstance(roaster.create_screen_capturer(), roaster.PipeWireScreenCapturer)

    def test_forge_dry_run_no_key_needed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ref = Path(td) / "ref.png"
            Image.new("RGB", (128, 128), (255, 180, 120)).save(ref)
            out = forge.forge_character(
                reference_image=ref,
                out_dir=Path(td) / "chars",
                char_id="test_bot",
                preset="mini",
                dry_run=True,
            )
            self.assertTrue(str(out).endswith("test_bot"))


if __name__ == "__main__":
    unittest.main()
