"""Offline checks for frame pacing, local peer updates and screen downsampling."""

import base64
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QBuffer, QEvent, QIODevice, QPointF, Qt
from PyQt5.QtGui import QImage, QMouseEvent, QPainter, QPixmap
from PyQt5.QtWidgets import QApplication

from chibi_pet import pet_link, runtime
from chibi_pet.roaster import prepare_image_and_thumb
from chibi_pet.schema import load_character

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sys.platform == "darwin":
            QApplication.addLibraryPath(str(Path(runtime.PyQt5.__file__).parent / "Qt5" / "plugins"))
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        with patch.object(runtime, "CONFIG_ROOT", self.root):
            self.pet = runtime.ChibiPetWindow(load_character(EXAMPLES / "pixel_fox"), headless=True)
        self.addCleanup(self.pet.close)

    def test_idle_dedup_blink_and_activity(self):
        pet = self.pet
        with patch.object(pet, "update") as paint:
            pet._schedule_paint(1.0)
            pet._schedule_paint(1.1)
            self.assertEqual(paint.call_count, 1)
            self.assertEqual(pet.timer.interval(), 40)
            pet.bob_y = 1.0
            pet._schedule_paint(1.2)
            self.assertEqual(paint.call_count, 2)
            pet.bob_y = 1.2
            pet._schedule_paint(1.23)
            self.assertEqual(paint.call_count, 2)
            pet.raw_pixmaps["idle_2"] = pet.raw_pixmaps["wave"]
            pet.is_blinking = True
            pet._schedule_paint(1.24)
            self.assertEqual(paint.call_count, 3)
            for state in ("walk", "fall", "happy"):
                pet.set_pose(state)
                pet._schedule_paint(1.25)
                self.assertEqual(pet.timer.interval(), 16)

    def test_overlay_clears_and_manual_flight_wakes(self):
        pet = self.pet
        with patch.object(pet, "update") as paint:
            pet.say("Hello")
            pet._schedule_paint(0)
            self.assertEqual(pet.timer.interval(), 16)
            pet.bubble_life = 1
            pet._schedule_paint(0.5)
            self.assertEqual(pet.timer.interval(), 40)
            paint.reset_mock()
            pet.bubble_life = 0
            pet._schedule_paint(0.51)
            paint.assert_called_once_with()
            pet.wasd_control = True
            pet.wasd_keys.add("w")
            pet._schedule_paint(0.52)
            self.assertEqual(pet.timer.interval(), 16)

    def test_drag_starts_and_restores_active_rate(self):
        p = self.pet
        point = QPointF(90, 150)
        start = point + QPointF(p.pos())
        p.mousePressEvent(
            QMouseEvent(QEvent.MouseButtonPress, point, start, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        )
        dest = start + QPointF(0, -30)
        p.mouseMoveEvent(
            QMouseEvent(QEvent.MouseMove, point, dest, Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
        )
        self.assertTrue(p.dragging)
        p._schedule_paint(1)
        self.assertEqual(p.timer.interval(), 16)

    def test_timers_use_elapsed_time_while_physics_is_capped(self):
        pet = self.pet
        pet.pomo_mode, pet.pomo_remaining = "focus", 120
        pet.roaster = Mock()
        pet._last_t = 10.0
        with patch("chibi_pet.runtime.time.perf_counter", return_value=10.4):
            pet._tick()
        self.assertAlmostEqual(pet.pomo_remaining, 119.6)
        self.assertAlmostEqual(pet.roaster.tick.call_args.args[0], 0.4)
        self.assertAlmostEqual(pet.global_time, 0.05)

    def test_reused_poses_share_a_bounded_cache(self):
        pet = self.pet
        self.assertEqual(pet._sprite.cache_info().currsize, 0)
        for image in pet.raw_pixmaps.values():
            for mirrored in (False, True):
                pet._sprite(image, 173, mirrored)
        self.assertEqual(pet._sprite.cache_info().currsize, 2 * len(pet.loaded_custom))
        for size in range(180, 210):
            pet._sprite(pet.raw_pixmaps["idle_1"], size, False)
        self.assertEqual(pet._sprite.cache_info().currsize, 12)

    def test_trim_preserves_pixels_and_anchor_for_both_directions(self):
        for mirrored in (False, True):
            source = self.pet.raw_pixmaps["wave"]
            whole = source.scaled(173, 173, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            if mirrored:
                whole = QPixmap.fromImage(whole.toImage().mirrored(True, False))
            sprite, origin = self.pet._sprite(source, 173, mirrored)
            self.assertLess(sprite.width(), whole.width())
            rebuilt = QPixmap(whole.size())
            rebuilt.fill(Qt.transparent)
            painter = QPainter(rebuilt)
            painter.drawPixmap(origin, sprite)
            painter.end()
            self.assertEqual(rebuilt.toImage(), whole.toImage())

    def test_idle_poll_receives_events_without_rebuilding_snapshots(self):
        received = Mock()
        registry = patch.object(pet_link, "PEERS_DIR", self.root)
        registry.start()
        self.addCleanup(registry.stop)
        a = pet_link.PetLink("a", "A")
        b = pet_link.PetLink("b", "B", received)
        self.addCleanup(a.close)
        self.addCleanup(b.close)
        snap = Mock(side_effect=self.pet._make_snapshot)
        with patch("chibi_pet.pet_link.time.time", return_value=100.0) as now:
            b.poll(snap)
            a.poll(self.pet._make_snapshot)
            self.assertEqual(a.send_event("say_reply", "b", {"text": "OK"}), 1)
            b.poll(snap)
            received.assert_called_once_with("say_reply", "a", {"text": "OK"})
            snap.assert_called_once()
            with patch.object(b, "_write_peer_file") as write:
                now.return_value = 100.35
                b.poll(snap)
                self.assertEqual(snap.call_count, 2)
                write.assert_not_called()
                b.poll(snap, force_beacon=True)
                write.assert_called_once()

    def test_screenshot_width_and_change_detection(self):
        for width, height, result in [(2560, 1440, (1280, 720)), (800, 600, (800, 600))]:
            image = QImage(width, height, QImage.Format_RGB32)
            image.fill(Qt.white)
            buf = QBuffer()
            buf.open(QIODevice.WriteOnly)
            self.assertTrue(image.save(buf, "JPEG"))
            encoded, thumbnail, luma = prepare_image_and_thumb(bytes(buf.data()))
            decoded = QImage.fromData(base64.b64decode(encoded))
            self.assertEqual((decoded.width(), decoded.height()), result)
            self.assertEqual(len(thumbnail), 64 * 36)
            self.assertGreater(luma, 250)
