"""Exercise the agent handoff with local artwork and no network access."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from chibi_pet.__main__ import main
from chibi_pet.schema import POSE_PRESETS, load_character
from chibi_pet.sprites import pack_character


class AgentPackTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pet = Path(temp.name) / "characters" / "lizi"
        (self.pet / "raw").mkdir(parents=True)
        self.manifest = self.pet / "character.json"
        self.manifest.write_text(json.dumps({
            "id": "lizi", "display_name": "栗子", "lines": {"greet": ["可可要凉了！"]},
            "sprite": {"frames_dir": "frames", "foot_y": 470},
        }), encoding="utf-8")
        source = Path(__file__).resolve().parents[1] / "examples" / "pixel_fox" / "frames"
        for pose in POSE_PRESETS["mini"]:
            shutil.copyfile(source / f"{pose}.png", self.pet / "raw" / f"{pose}.png")

    def test_pack_and_launch(self):
        original = self.manifest.read_bytes()
        with (
            patch.object(sys, "argv", ["chibi-forge", "pack", str(self.pet), "--run"]),
            patch("chibi_pet.runtime.run_character", return_value=0) as launch,
        ):
            self.assertEqual(main(), 0)
            launch.assert_called_once_with(self.pet)
        self.assertEqual(original, self.manifest.read_bytes())
        pet = load_character(self.pet)
        self.assertEqual(pet.lines["greet"], ["可可要凉了！"])
        self.assertTrue((self.pet / "qa_sheet.png").is_file())
        for pose in POSE_PRESETS["mini"]:
            with Image.open(pet.frames_path / f"{pose}.png") as im:
                self.assertEqual(im.size, (512, 512))
                self.assertEqual(im.mode, "RGBA")
                self.assertAlmostEqual(im.getbbox()[3], 470, delta=2)

    def test_missing_poses_reported_before_writing(self):
        with self.assertRaisesRegex(FileNotFoundError, "idle_2.png.*walk_1.png"):
            pack_character(self.pet, "standard")
        self.assertFalse((self.pet / "frames").exists())

    def test_id_matches_destination(self):
        other = self.pet.rename(self.pet.with_name("other"))
        with self.assertRaisesRegex(ValueError, "folder name"):
            pack_character(other)
