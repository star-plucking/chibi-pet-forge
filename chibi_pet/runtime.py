"""Adaptive PyQt5 desktop pet runtime driven purely by character.json."""

from __future__ import annotations

import json
import math
import os
import random
import sys
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" and "QT_QPA_PLATFORM" not in os.environ:
    os.environ["QT_QPA_PLATFORM"] = "xcb"

import PyQt5
from PyQt5.QtCore import QLockFile, QPoint, QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QIcon, QImage, QPainter, QPen, QPixmap, QPolygonF, QRadialGradient
from PyQt5.QtWidgets import QAction, QApplication, QMenu, QMessageBox, QSystemTrayIcon, QWidget

from .pet_link import CONFIG_ROOT, PeerSnapshot, PetLink
from .roaster import ROASTER_CONFIG_PATH, RoastResult, ScreenRoaster
from .schema import FRAME_FALLBACKS, STANDARD_POSES, CharacterManifest, load_character

WASD_KEYS = {Qt.Key_A: "a", Qt.Key_D: "d", Qt.Key_W: "w", Qt.Key_S: "s"}
ACTIVE_MS = 16
IDLE_MS = 40
IDLE_PAINT_SECONDS = 0.07  # At 40 ms per tick, draw gentle motion every other tick.


def _scaled_sprite(source: QPixmap, size: int, mirrored: bool) -> tuple[QPixmap, QPoint]:
    """Trim after scaling and mirroring so the offset preserves the original foot anchor."""
    pixmap = source.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    if mirrored:
        pixmap = QPixmap.fromImage(pixmap.toImage().mirrored(True, False))

    alpha = pixmap.toImage().convertToFormat(QImage.Format_Alpha8)
    data = alpha.constBits().asstring(alpha.sizeInBytes())
    width, stride = alpha.width(), alpha.bytesPerLine()
    left, top, right, bottom = width, alpha.height(), 0, 0
    for y in range(alpha.height()):
        row = data[y * stride:y * stride + width]
        end = len(row.rstrip(b"\0"))
        if end:
            left = min(left, width - len(row.lstrip(b"\0")))
            right = max(right, end)
            top = min(top, y)
            bottom = y + 1

    if not right:
        return pixmap, QPoint()
    bounds = QRect(left, top, right - left, bottom - top)
    # Leave a transparent border for smooth filtering during rotation.
    bounds = bounds.adjusted(-2, -2, 2, 2).intersected(pixmap.rect())
    return pixmap.copy(bounds), bounds.topLeft()


@dataclass
class Particle:
    kind: str
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: Tuple[int, int, int]


class ChibiPetWindow(QWidget):
    """Frameless transparent animated desktop pet window for any CharacterManifest."""

    _roast_result_sig = pyqtSignal(object)
    _roast_status_sig = pyqtSignal(str)

    def __init__(self, manifest: CharacterManifest, headless: bool = False) -> None:
        super().__init__()
        self.manifest = manifest
        self.headless = headless
        self.state_path = CONFIG_ROOT / f"state_{manifest.id}.json"
        self.cfg = self._load_state()

        self.sprite_size = max(110, min(360, int(self.cfg.get("sprite_size", manifest.sprite_size))))
        self.on_top = bool(self.cfg.get("on_top", True))
        self.auto_walk = bool(self.cfg.get("auto_walk", True))
        self.show_bubbles = bool(self.cfg.get("show_bubbles", True))
        self.flight_enabled = bool(self.cfg.get("flight_enabled", manifest.flight_enabled))
        self.wasd_control = False
        self.wasd_keys: set[str] = set()

        self.state = "idle"
        self.state_time = 0.0
        self.state_duration = 0.0
        self.global_time = 0.0
        self.walk_dir = -1.0
        self.walk_phase = 0.0
        self.facing_right = False
        self.bob_y = 0.0
        self.angle_deg = 0.0
        self.v_angle = 0.0
        self.squash_x = 1.0
        self.squash_y = 1.0
        self.v_squash = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.pos_x = 0.0
        self.pos_y = 0.0
        self.is_blinking = False
        self.blink_timer = random.uniform(2.5, 4.5)
        self.next_auto_time = random.uniform(7.0, 14.0)
        self.click_times: List[float] = []
        self.dragging = False
        self.drag_offset = QPoint()
        self.drag_prev = (0.0, 0.0)
        self.drag_vx = 0.0
        self.drag_vy = 0.0
        self.particles: List[Particle] = []
        self.bubble_text = ""
        self.bubble_life = 0.0
        self.bubble_max = 3.2
        self.raincloud_life = 0.0
        self.pomo_mode: Optional[str] = None
        self.pomo_remaining = 0.0
        self.active_screen_idx = 0

        self.raw_pixmaps: Dict[str, QPixmap] = {}
        # Several pose names can resolve to one source image in a small pack.
        self._sprite = lru_cache(maxsize=12)(_scaled_sprite)
        self._last_pose = None
        self._last_bob = 0.0
        self._next_idle_paint = 0.0
        self.loaded_custom: set[str] = set()

        self._update_metrics()
        self._load_sprites()

        if sys.platform == "darwin":
            self.setAttribute(Qt.WA_MacAlwaysShowToolWindow, True)
        self.setAcceptDrops(False)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)
        self._apply_window_flags()
        self.resize(self.win_w, self.win_h)
        self._place_bottom_right(int(self.cfg.get("screen", 0)))

        self.link: Optional[PetLink] = None
        self.roaster: Optional[ScreenRoaster] = None
        self.tray: Optional[QSystemTrayIcon] = None
        if not headless:
            self.link = PetLink(manifest.id, manifest.display_name, on_event=self._on_peer_event)
            self._roast_result_sig.connect(self._on_roast_result)
            self._roast_status_sig.connect(lambda m: self.say(m, self._duration_for(m)))
            self.roaster = ScreenRoaster(
                manifest=manifest,
                on_result=self._roast_result_sig.emit,
                on_status=self._roast_status_sig.emit,
                get_peer=self._first_peer,
            )
            self._setup_tray()
            self.say(self._line("startup"), 3.4)

        self._last_t = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.setInterval(ACTIVE_MS)
        self.timer.timeout.connect(self._tick)
        if not headless:
            self.timer.start()

    def _load_state(self) -> Dict[str, object]:
        if self.state_path.exists():
            try:
                return json.loads(self.state_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save_state(self) -> None:
        if self.headless:
            return
        CONFIG_ROOT.mkdir(parents=True, exist_ok=True)
        data = {
            "sprite_size": self.sprite_size,
            "on_top": self.on_top,
            "auto_walk": self.auto_walk,
            "show_bubbles": self.show_bubbles,
            "flight_enabled": self.flight_enabled,
            "screen": self.active_screen_idx,
        }
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, self.state_path)

    def _line(self, key: str) -> str:
        pool = self.manifest.lines.get(key) or self.manifest.lines.get("greet") or ["Hi!"]
        return random.choice(pool)

    def _duration_for(self, text: str) -> float:
        return max(2.8, min(9.5, 2.0 + len(text or "") * 0.14))

    def _update_metrics(self) -> None:
        s = self.sprite_size
        self.pad_x = max(72, int(round(s * 0.45)))
        self.pad_top = max(116, int(round(s * 0.56)))
        self.win_w = s + self.pad_x * 2
        self.win_h = s + self.pad_top + 6
        self.ground_y = float(self.win_h - 6)

    def _load_sprites(self) -> None:
        loaded: Dict[str, QPixmap] = {}
        for pose in STANDARD_POSES:
            p = self.manifest.frames_path / f"{pose}.png"
            if p.exists():
                pm = QPixmap(str(p))
                if not pm.isNull():
                    loaded[pose] = pm
        if not loaded:
            raise FileNotFoundError(f"No PNG frames found in {self.manifest.frames_path}")
        self.loaded_custom = set(loaded.keys())
        base_pm = loaded.get("idle_1") or next(iter(loaded.values()))
        for pose in STANDARD_POSES:
            if pose in loaded:
                self.raw_pixmaps[pose] = loaded[pose]
                continue
            picked = base_pm
            for fb in FRAME_FALLBACKS.get(pose, ("idle_1",)):
                if fb in loaded:
                    picked = loaded[fb]
                    break
            self.raw_pixmaps[pose] = picked

    def _apply_window_flags(self) -> None:
        flags = Qt.FramelessWindowHint | Qt.Tool
        if self.on_top:
            flags |= Qt.WindowStaysOnTopHint
        vis = self.isVisible()
        self.setWindowFlags(flags)
        if vis:
            self.show()

    def _screen_avail(self, idx: Optional[int] = None) -> QRectF:
        screens = QApplication.screens()
        if not screens:
            return QRectF(0, 0, 1280, 720)
        i = self.active_screen_idx if idx is None else max(0, min(len(screens) - 1, idx))
        g = screens[i].availableGeometry()
        return QRectF(g.x(), g.y(), g.width(), g.height())

    def _floor_pos_y(self) -> float:
        av = self._screen_avail()
        return av.top() + av.height() - self.win_h

    def _place_bottom_right(self, idx: int = 0) -> None:
        screens = QApplication.screens()
        self.active_screen_idx = max(0, min(len(screens) - 1, idx)) if screens else 0
        av = self._screen_avail()
        self.pos_x = av.left() + av.width() - self.win_w - 24
        self.pos_y = av.bottom() - self.win_h
        self.move(int(round(self.pos_x)), int(round(self.pos_y)))

    def _first_peer(self) -> Optional[PeerSnapshot]:
        peers = self.link.all_peers() if self.link else []
        return peers[0] if peers else None

    def _make_snapshot(self) -> PeerSnapshot:
        return PeerSnapshot(
            pet_id=self.manifest.id,
            display_name=self.manifest.display_name,
            pid=os.getpid(),
            port=self.link.port if self.link else 0,
            screen=self.active_screen_idx,
            x=self.pos_x,
            y=self.pos_y,
            w=self.win_w,
            h=self.win_h,
            center_x=self.pos_x + self.win_w * 0.5,
            floor_y=self._floor_pos_y(),
            sprite_size=self.sprite_size,
            state=self.state,
            facing_right=self.facing_right,
            pomo_mode=self.pomo_mode,
            pomo_remaining=self.pomo_remaining,
            personality=self.manifest.personality[:160],
        )

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(QIcon(self.raw_pixmaps["idle_1"]), self)
        tray.setToolTip(f"{self.manifest.display_name} — ChibiPet Forge")
        menu = QMenu()
        menu.addAction("AI Screen Roast").triggered.connect(self._trigger_roast)
        menu.addAction("Bring to corner").triggered.connect(lambda: self._place_bottom_right(self.active_screen_idx))
        menu.addSeparator()
        menu.addAction("Quit").triggered.connect(self._quit_app)
        tray.setContextMenu(menu)
        tray.show()
        self.tray = tray

    def set_pose(self, state: str, duration: float = 4.0, line: Optional[str] = None) -> None:
        self.state = state
        self.state_time = 0.0
        self.state_duration = duration
        if line:
            self.say(line, self._duration_for(line))
        if state in ("happy",):
            self._spawn("heart", 4, (255, 118, 152))
        elif state == "cheer":
            self._spawn("confetti", 14, (255, 210, 90))
        elif state == "cry":
            self.raincloud_life = max(self.raincloud_life, duration)

    def say(self, text: str, duration: float = 3.2) -> None:
        if not self.show_bubbles:
            return
        self.bubble_text = text
        self.bubble_max = max(1.5, duration)
        self.bubble_life = self.bubble_max

    def _spawn(self, kind: str, count: int, color: Tuple[int, int, int]) -> None:
        cx = self.win_w * 0.5
        for _ in range(count):
            self.particles.append(
                Particle(
                    kind=kind,
                    x=cx + random.uniform(-self.sprite_size * 0.3, self.sprite_size * 0.3),
                    y=self.pad_top + self.sprite_size * random.uniform(0.1, 0.35),
                    vx=random.uniform(-42, 42),
                    vy=random.uniform(-90, -30),
                    life=0.0,
                    max_life=random.uniform(0.9, 1.8),
                    size=random.uniform(5.0, 9.0),
                    color=color,
                )
            )

    def _apply_fx(self, fx: str) -> None:
        if fx == "hearts":
            self._spawn("heart", 6, (255, 110, 145))
        elif fx == "sparkles":
            self._spawn("spark", 10, (255, 215, 95))
        elif fx == "confetti":
            self._spawn("confetti", 18, (110, 215, 255))
        elif fx == "petals":
            self._spawn("spark", 6, (255, 175, 205))
        elif fx == "rain":
            self.raincloud_life = max(self.raincloud_life, 3.6)

    def _trigger_roast(self) -> None:
        if self.roaster:
            self.roaster.trigger_now(manual=True, screen_idx=self.active_screen_idx)

    def _on_roast_result(self, res: object) -> None:
        if not isinstance(res, RoastResult):
            return
        dur = self._duration_for(res.line)
        self.set_pose(res.state, duration=max(dur, 4.5), line=res.line)
        self._apply_fx(res.fx)
        peer = self._first_peer()
        if res.peer_line and peer is not None and self.link is not None:
            p_dur = self._duration_for(res.peer_line)
            delay = max(1200, min(4000, int(dur * 550)))
            QTimer.singleShot(
                delay,
                lambda: self.link
                and self.link.send_event("say_reply", peer.pet_id, {"text": res.peer_line, "state": res.peer_state, "fx": res.fx, "duration": p_dur}),
            )
            if res.followup:
                f_delay = delay + max(1800, min(4600, int(p_dur * 680)))
                QTimer.singleShot(f_delay, lambda: self.say(res.followup, self._duration_for(res.followup)))
        elif res.followup:
            QTimer.singleShot(max(2000, int(dur * 750)), lambda: self.say(res.followup, self._duration_for(res.followup)))

    def _on_peer_event(self, kind: str, sender: str, payload: Dict[str, object]) -> None:
        if kind == "say_reply":
            text = str(payload.get("text") or "")
            st = str(payload.get("state") or "happy")
            dur = float(payload.get("duration") or self._duration_for(text))
            self.set_pose(st, duration=max(dur, 4.0), line=text)
            self._apply_fx(str(payload.get("fx") or "none"))
        elif kind == "pomo_sync":
            self.pomo_mode = str(payload.get("mode") or "focus")
            self.pomo_remaining = float(payload.get("seconds") or 1500.0)
        elif kind == "pomo_stop":
            self.pomo_mode = None
            self.pomo_remaining = 0.0

    def _current_frame(self) -> str:
        t = self.state_time
        if self.dragging:
            return "drag_1" if int(t * 7.5) % 2 == 0 else "drag_2"
        if self.state == "walk":
            return ("walk_1", "idle_1", "walk_2", "idle_1")[int(self.walk_phase / (math.pi * 0.5)) % 4]
        if self.state == "sleep":
            return "sleep_1" if int(self.global_time * 1.1) % 2 == 0 else "sleep_2"
        if self.state == "happy":
            return "happy_1" if int(t * 6.0) % 2 == 0 else "happy_2"
        if self.state == "cry":
            return "cry_1" if int(t * 6.5) % 2 == 0 else "cry_2"
        if self.state == "watch":
            return "watch_2" if self.is_blinking else "watch_1"
        if self.state == "peek":
            return "peek_edge"
        if self.state in STANDARD_POSES:
            return self.state
        return "idle_2" if self.is_blinking else "idle_1"

    def _tick(self) -> None:
        now = time.perf_counter()
        elapsed = now - self._last_t
        dt = max(0.001, min(0.05, elapsed))
        self._last_t = now
        self.global_time += dt
        self.state_time += dt

        if self.bubble_life > 0:
            self.bubble_life = max(0.0, self.bubble_life - dt)
        if self.raincloud_life > 0:
            self.raincloud_life = max(0.0, self.raincloud_life - dt)
        if self.pomo_mode:
            self.pomo_remaining -= elapsed
            if self.pomo_remaining <= 0:
                self.pomo_mode = None
                self.set_pose("cheer", 4.0, self._line("cheer"))

        if self.roaster:
            self.roaster.tick(elapsed, allow_auto=(not self.dragging and self.state != "sleep"), screen_idx=self.active_screen_idx)
        if self.link:
            self.link.poll(self._make_snapshot)

        self.blink_timer -= dt
        if self.blink_timer <= 0:
            self.is_blinking = not self.is_blinking
            self.blink_timer = 0.14 if self.is_blinking else random.uniform(2.6, 5.2)

        av = self._screen_avail()
        floor_y = av.bottom() - self.win_h
        bob = math.sin(self.global_time * 2.4) * 1.4
        ang = 0.0

        if self.dragging:
            ang = max(-18.0, min(18.0, -self.drag_vx * 0.025))
            self.drag_vx *= math.pow(0.08, dt)
        elif self.wasd_control and self.wasd_keys:
            dx = int("d" in self.wasd_keys) - int("a" in self.wasd_keys)
            dy = (int("s" in self.wasd_keys) - int("w" in self.wasd_keys)) if self.flight_enabled else 0
            spd = max(210.0, self.sprite_size * 1.3) * dt / max(1.0, math.hypot(dx, dy))
            self.pos_x = max(av.left(), min(av.left() + av.width() - self.win_w, self.pos_x + dx * spd))
            if self.flight_enabled:
                self.pos_y = max(av.top() - self.pad_top + 12, min(floor_y, self.pos_y + dy * spd))
            if dx:
                self.facing_right = dx > 0
                self.walk_phase += dt * 7.8
        elif self.state == "fall":
            self.vy += 1900.0 * dt
            self.pos_x = max(av.left(), min(av.left() + av.width() - self.win_w, self.pos_x + self.vx * dt))
            self.pos_y += self.vy * dt
            if self.pos_y >= floor_y:
                self.pos_y = floor_y
                self.vx = self.vy = 0.0
                self.state = "idle"
        elif self.state == "walk":
            self.pos_x += self.walk_dir * max(48.0, self.sprite_size * 0.34) * dt
            self.walk_phase += dt * 7.4
            bob = -abs(math.sin(self.walk_phase)) * 3.0
            if self.pos_x <= av.left():
                self.pos_x, self.walk_dir, self.facing_right = av.left(), 1.0, True
            elif self.pos_x >= av.left() + av.width() - self.win_w:
                self.pos_x, self.walk_dir, self.facing_right = av.left() + av.width() - self.win_w, -1.0, False
            if self.state_duration > 0 and self.state_time >= self.state_duration:
                self.state = "idle"
        else:
            if not self.wasd_control and abs(self.pos_y - floor_y) > 0.5:
                self.pos_y += (floor_y - self.pos_y) * min(1.0, dt * 12.0)
            if self.state != "idle" and self.state_duration > 0 and self.state_time >= self.state_duration:
                self.state = "idle"
            if self.state == "idle" and not self.wasd_control:
                self.next_auto_time -= dt
                if self.next_auto_time <= 0:
                    self.next_auto_time = random.uniform(9.0, 18.0)
                    if self.auto_walk and random.random() < 0.4:
                        self.walk_dir = random.choice([-1.0, 1.0])
                        self.facing_right = self.walk_dir > 0
                        self.set_pose("walk", random.uniform(3.5, 7.0))
                    else:
                        pick = random.choice(["watch", "typing", "tea", "cheer", "wave"])
                        self.set_pose(pick, 4.8)

        self.bob_y += (bob - self.bob_y) * min(1.0, dt * 14.0)
        self.angle_deg += (ang - self.angle_deg) * min(1.0, dt * 12.0)
        x, y = round(self.pos_x), round(self.pos_y)
        if self.x() != x or self.y() != y:
            self.move(x, y)

        if self.particles:
            self.particles = [p for p in self.particles if self._step_particle(p, dt)]
        self._schedule_paint(now)

    def _schedule_paint(self, now: float) -> None:
        fading = self.bubble_life > 0 and (
            self.bubble_life < 0.4 or self.bubble_max - self.bubble_life < 0.18
        )
        active = (
            self.dragging
            or self.wasd_keys
            or self.particles
            or fading
            or self.state in ("walk", "fall", "happy", "cry", "drag")
            or abs(self.angle_deg) > 0.05
        )
        interval = ACTIVE_MS if active else IDLE_MS
        if self.timer.interval() != interval:
            self.timer.setInterval(interval)

        if active:
            self._last_pose = None
            self.update()
            return

        # A new pose, blink or line must be visible immediately, including the
        # first frame after particles disappear or a speech bubble fades out.
        pose = (
            self.raw_pixmaps[self._current_frame()],
            self.facing_right,
            self.bubble_text if self.bubble_life else "",
        )
        if pose != self._last_pose:
            self._last_pose = pose
            self.update()
        else:
            if now < self._next_idle_paint or abs(self.bob_y - self._last_bob) < 0.1:
                return
            # Only the sprite and its shadow move during quiet breathing.
            top = self.pad_top - 8
            self.update(0, top, self.win_w, self.win_h - top)
        self._last_bob = self.bob_y
        self._next_idle_paint = now + IDLE_PAINT_SECONDS

    def _step_particle(self, p: Particle, dt: float) -> bool:
        p.life += dt
        if p.life >= p.max_life:
            return False
        p.x += p.vx * dt
        p.y += p.vy * dt
        if p.kind == "confetti":
            p.vy += 170.0 * dt
        return True

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        frame = self._current_frame()
        pm, offset = self._sprite(self.raw_pixmaps[frame], self.sprite_size, self.facing_right)

        # Ground contact shadow
        sh_cx = self.win_w * 0.5
        sh_w = self.sprite_size * 0.48
        grad = QRadialGradient(QPointF(sh_cx, self.ground_y), sh_w * 0.5)
        grad.setColorAt(0.0, QColor(32, 26, 48, 70))
        grad.setColorAt(1.0, QColor(32, 26, 48, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawEllipse(QRectF(sh_cx - sh_w * 0.5, self.ground_y - 4, sh_w, 8))

        p.save()
        p.translate(self.win_w * 0.5, self.ground_y + self.bob_y)
        p.rotate(self.angle_deg)
        origin = QPointF(-self.sprite_size * 0.5, -self.sprite_size * (self.manifest.foot_y / 512.0))
        p.drawPixmap(origin + QPointF(offset), pm)
        p.restore()

        for pt in self.particles:
            a = int(255 * max(0.0, 1.0 - pt.life / pt.max_life))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(pt.color[0], pt.color[1], pt.color[2], a))
            p.drawEllipse(QPointF(pt.x, pt.y), pt.size * 0.5, pt.size * 0.5)

        if self.bubble_life > 0 and self.bubble_text:
            self._draw_bubble(p)
        p.end()

    def _draw_bubble(self, p: QPainter) -> None:
        fade = min(1.0, self.bubble_life / 0.4, (self.bubble_max - self.bubble_life) / 0.18)
        f = QFont()
        f.setPointSize(9)
        f.setBold(True)
        p.setFont(f)
        fm = QFontMetricsF(f)
        max_tw = min(self.win_w - 20, max(190.0, self.sprite_size * 1.15))
        tr = fm.boundingRect(QRectF(0, 0, max_tw, 200), Qt.TextWordWrap, self.bubble_text)
        bw, bh = max(72.0, tr.width() + 20.0), tr.height() + 12.0
        bx = max(8.0, min(self.win_w - bw - 8.0, self.win_w * 0.5 - bw * 0.5))
        by = max(6.0, self.pad_top - bh - 12.0)

        p.save()
        p.setOpacity(max(0.0, min(1.0, fade)))
        p.setPen(QPen(QColor(self.manifest.bubble_border), 2.0))
        p.setBrush(QColor(self.manifest.bubble_bg))
        p.drawRoundedRect(QRectF(bx, by, bw, bh), 10, 10)
        cx = self.win_w * 0.5
        p.drawPolygon(QPolygonF([QPointF(cx - 6, by + bh - 1), QPointF(cx + 6, by + bh - 1), QPointF(cx, by + bh + 6)]))
        p.setPen(QColor(self.manifest.bubble_text))
        p.drawText(QRectF(bx + 10, by + 5, bw - 20, bh - 8), Qt.AlignCenter | Qt.TextWordWrap, self.bubble_text)
        p.restore()

    def wheelEvent(self, event) -> None:
        delta = 14 if event.angleDelta().y() > 0 else -14
        old_cx = self.pos_x + self.win_w * 0.5
        size = max(110, min(360, self.sprite_size + delta))
        if size == self.sprite_size:
            return
        self.sprite_size = size
        self._update_metrics()
        self._sprite.cache_clear()
        self._last_pose = None
        self.resize(self.win_w, self.win_h)
        self.pos_x = old_cx - self.win_w * 0.5
        self.pos_y = self._floor_pos_y()
        self._save_state()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.RightButton:
            self._show_menu(event.globalPos())
            return
        if event.button() != Qt.LeftButton:
            return
        self.activateWindow()
        self.setFocus()
        self.dragging = False
        self.drag_offset = event.globalPos() - self.pos()
        self.drag_prev = (float(event.globalX()), time.perf_counter())

    def mouseMoveEvent(self, event) -> None:
        if not (event.buttons() & Qt.LeftButton):
            return
        if not self.dragging and (event.globalPos() - (self.pos() + self.drag_offset)).manhattanLength() > 5:
            self.dragging = True
            self.state = "drag"
        if self.dragging:
            now = time.perf_counter()
            dt = max(0.004, now - self.drag_prev[1])
            self.drag_vx = (event.globalX() - self.drag_prev[0]) / dt
            self.drag_prev = (float(event.globalX()), now)
            self.pos_x = event.globalX() - self.drag_offset.x()
            self.pos_y = event.globalY() - self.drag_offset.y()
            self.move(int(round(self.pos_x)), int(round(self.pos_y)))

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        if self.dragging:
            self.dragging = False
            if self.pos_y < self._floor_pos_y() - 6:
                self.vx = max(-480.0, min(480.0, self.drag_vx * 0.3))
                self.vy = 0.0
                self.state = "fall"
            else:
                self.state = "idle"
            return
        now = time.perf_counter()
        self.click_times = [t for t in self.click_times if now - t < 1.8] + [now]
        if len(self.click_times) >= 4:
            self.click_times.clear()
            self.set_pose("cry", 3.6, self._line("cry"))
        elif self.state == "sleep":
            self.set_pose("wave", 2.5, self._line("wake"))
        else:
            self.set_pose("wave", 2.4, self._line("greet"))

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            if self.state == "sleep":
                self.set_pose("wave", 2.4, self._line("wake"))
            else:
                self.set_pose("sleep", 0.0, self._line("sleep"))

    def keyPressEvent(self, event) -> None:
        k = event.key()
        if k == Qt.Key_M:
            self.wasd_control = not self.wasd_control
            self.wasd_keys.clear()
            self.say("WASD/M flight ON!" if self.wasd_control else "Manual mode OFF.", 2.2)
            return
        if self.wasd_control and k in WASD_KEYS:
            self.wasd_keys.add(WASD_KEYS[k])
            return
        if k == Qt.Key_Escape:
            self._quit_app()
        elif k == Qt.Key_Space:
            self.set_pose("wave", 2.4, self._line("greet"))
        elif k == Qt.Key_T:
            self.set_pose("tea", 5.0, self._line("tea"))
        elif k == Qt.Key_G:
            self.set_pose("cheer", 3.8, self._line("cheer"))
        elif k == Qt.Key_P:
            self.set_pose("happy", 3.0, self._line("pat"))
        elif k == Qt.Key_S:
            self.set_pose("sleep", 0.0, self._line("sleep"))

    def keyReleaseEvent(self, event) -> None:
        if event.key() in WASD_KEYS:
            self.wasd_keys.discard(WASD_KEYS[event.key()])

    def _show_menu(self, pos: QPoint) -> None:
        menu = QMenu(self)
        title = menu.addAction(f"{self.manifest.display_name}  ({len(self.loaded_custom)} custom sprites)")
        title.setEnabled(False)
        menu.addSeparator()

        if self.roaster:
            rm = menu.addMenu("AI Screen Roast")
            rm.addAction(f"Backend: {self.roaster.backend_label}").setEnabled(False)
            rm.addAction("Roast screen now").triggered.connect(self._trigger_roast)
            a_on = QAction("Auto-roast timer (default off)", rm, checkable=True)
            a_on.setChecked(self.roaster.enabled)
            a_on.triggered.connect(lambda c: self.roaster and self.roaster.set_enabled(c))
            rm.addAction(a_on)
            rm.addSeparator()
            rm.addAction("Compact memory now").triggered.connect(lambda: self.roaster and self.roaster.compact_memory(True))
            rm.addAction("View memory").triggered.connect(
                lambda: self.roaster and QMessageBox.information(self, f"{self.manifest.display_name} Memory", self.roaster.memory.format_preview())
            )
            rm.addAction("Clear roast history (keeps lore)").triggered.connect(lambda: self.roaster and self.roaster.memory.clear())

        pm = menu.addMenu("Poses")
        for label, st in [
            ("Wave", "wave"), ("Typing", "typing"), ("Watch", "watch"),
            ("Facepalm", "facepalm"), ("Shock", "shock"), ("Pout", "pout"),
            ("Tea", "tea"), ("Cheer", "cheer"), ("Happy", "happy"), ("Cry", "cry"),
            ("Sleep", "sleep"),
        ]:
            pm.addAction(label).triggered.connect(lambda _=False, s=st: self.set_pose(s, 0.0 if s == "sleep" else 4.5, self._line(s)))

        menu.addSeparator()
        for label, attr in [("Auto walk", "auto_walk"), ("Flight (WASD/M)", "flight_enabled"), ("Bubbles", "show_bubbles"), ("Always on top", "on_top")]:
            a = QAction(label, menu, checkable=True)
            a.setChecked(getattr(self, attr))
            a.triggered.connect(lambda c, k=attr: self._toggle(k, c))
            menu.addAction(a)
        menu.addSeparator()
        menu.addAction("Quit (Esc)").triggered.connect(self._quit_app)
        menu.exec_(pos)

    def _toggle(self, attr: str, val: bool) -> None:
        setattr(self, attr, val)
        if attr == "on_top":
            self._apply_window_flags()
        elif attr == "show_bubbles" and not val:
            self.bubble_life = 0.0
        self._save_state()

    def _quit_app(self) -> None:
        self._save_state()
        if self.roaster:
            self.roaster.close()
        if self.link:
            self.link.close()
        if self.tray:
            self.tray.hide()
        QApplication.quit()


def run_character(target: Path | str) -> int:
    manifest = load_character(target)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    if sys.platform == "darwin":
        # Qt 5 can replace non-ASCII path components with question marks.
        QApplication.addLibraryPath(str(Path(PyQt5.__file__).parent / "Qt5" / "plugins"))
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    CONFIG_ROOT.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(CONFIG_ROOT / f"{manifest.id}.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        print(f"Character '{manifest.id}' is already running.")
        return 0

    win = ChibiPetWindow(manifest)
    win.show()
    return app.exec_()
