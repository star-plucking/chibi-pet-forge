"""Cross-platform AI screen roaster for any ChibiPet Forge character (single or multi-pet banter)."""

from __future__ import annotations

import base64
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .memory import PetMemory, post_chat_completions
from .pet_link import CONFIG_ROOT, PeerSnapshot
from .schema import CharacterManifest

ROASTER_CONFIG_PATH = CONFIG_ROOT / "roaster_config.json"

ROAST_STATES = (
    "watch", "happy", "cheer", "tea", "eat", "wave",
    "typing", "facepalm", "shock", "pout", "cry", "dizzy", "peek", "sleep", "walk",
)
FX_TYPES = ("none", "hearts", "sparkles", "confetti", "petals", "rain")

DEFAULT_ROASTER_CONFIG: Dict[str, Any] = {
    "enabled": False,
    "interval_seconds": 300,
    "diff_threshold": 0.025,
    "base_url": "",
    "model": "",
    "api_key": "",
    "api_key_env": "CHIBI_ROASTER_API_KEY",
    "max_tokens": 1024,
    "temperature": 0.85,
    "max_image_width": 1280,
    "jpeg_quality": 72,
    "timeout_seconds": 35,
    "chat_template_kwargs": None,
    "restore_token": "",
    "memory_enabled": True,
    "memory_model": "",
    "memory_compact_trigger": 12,
    "memory_keep_recent": 4,
    "memory_inject_recent": 5,
    "memory_max_tokens": 2048,
}


@dataclass
class RoastResult:
    line: str
    state: str = "watch"
    peer_id: str = ""
    peer_line: str = ""
    peer_state: str = "happy"
    followup: str = ""
    fx: str = "none"
    topic: str = ""
    elapsed_s: float = 0.0


def load_roaster_config() -> Dict[str, Any]:
    cfg = dict(DEFAULT_ROASTER_CONFIG)
    if ROASTER_CONFIG_PATH.exists():
        try:
            loaded = json.loads(ROASTER_CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except Exception:
            pass
    else:
        save_roaster_config(cfg)
    return cfg


def save_roaster_config(cfg: Dict[str, Any]) -> None:
    CONFIG_ROOT.mkdir(parents=True, exist_ok=True)
    tmp = ROASTER_CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, ROASTER_CONFIG_PATH)
    try:
        os.chmod(ROASTER_CONFIG_PATH, 0o600)
    except OSError:
        pass


def get_api_key(cfg: Dict[str, Any]) -> str:
    key = str(cfg.get("api_key") or "").strip()
    if key:
        return key
    env_name = str(cfg.get("api_key_env") or "CHIBI_ROASTER_API_KEY").strip()
    if env_name and os.environ.get(env_name, "").strip():
        return os.environ[env_name].strip()
    return os.environ.get("OPENAI_API_KEY", "").strip()


def _clean_text(text: Any, max_len: int = 140) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return (s[: max_len - 1].rstrip() + "…") if len(s) > max_len else s


def parse_roast_response(raw_text: str, peer_id: str = "") -> RoastResult:
    cleaned = re.sub(r"<think>.*?</think>", "", str(raw_text or ""), flags=re.S).strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.I | re.S).strip()
    obj: Optional[Dict[str, Any]] = None
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            obj = parsed
    except Exception:
        m = re.search(r"\{.*\}", cleaned, flags=re.S)
        if m:
            try:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, dict):
                    obj = parsed
            except Exception:
                obj = None
    if obj is None:
        return RoastResult(line=_clean_text(cleaned, 80) or "Hmm, lost my train of thought!")

    st = str(obj.get("state") or "watch").strip().lower()
    pst = str(obj.get("peer_state") or "happy").strip().lower()
    fx = str(obj.get("fx") or "none").strip().lower()
    return RoastResult(
        line=_clean_text(obj.get("line") or "...", 140),
        state=st if st in ROAST_STATES else "watch",
        peer_id=peer_id,
        peer_line=_clean_text(obj.get("peer_line") or "", 140),
        peer_state=pst if pst in ROAST_STATES else "happy",
        followup=_clean_text(obj.get("followup") or "", 120),
        fx=fx if fx in FX_TYPES else "none",
        topic=_clean_text(obj.get("topic") or "", 48),
    )


def prepare_image_and_thumb(raw_bytes: bytes, max_width: int = 1280, jpeg_quality: int = 72) -> Tuple[str, bytes, float]:
    try:
        from PyQt5.QtCore import QBuffer, QByteArray, QIODevice, Qt
        from PyQt5.QtGui import QImage, QImageReader

        buf_in = QBuffer()
        buf_in.setData(raw_bytes)
        buf_in.open(QIODevice.ReadOnly)
        reader = QImageReader(buf_in)
        size = reader.size()
        limit = max(320, int(max_width))
        if size.width() > limit:
            size.scale(limit, size.height(), Qt.KeepAspectRatio)
            reader.setScaledSize(size)
        img = reader.read()
        if img.isNull():
            raise RuntimeError("Failed to decode screenshot.")
        thumb = img.scaled(64, 36, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_Grayscale8)
        bpl = thumb.bytesPerLine()
        ptr = thumb.bits()
        ptr.setsize(bpl * thumb.height())
        buf = bytes(ptr)
        thumb_bytes = b"".join(buf[y * bpl : y * bpl + 64] for y in range(thumb.height()))
        luma = sum(thumb_bytes) / float(len(thumb_bytes)) if thumb_bytes else 0.0
        ba = QByteArray()
        qbuf = QBuffer(ba)
        qbuf.open(QIODevice.WriteOnly)
        img.save(qbuf, "JPEG", max(35, min(95, int(jpeg_quality))))
        qbuf.close()
        return base64.b64encode(bytes(ba)).decode("ascii"), thumb_bytes, luma
    except Exception:
        from PIL import Image

        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        thumb_bytes = img.resize((64, 36), Image.BILINEAR).convert("L").tobytes()
        luma = sum(thumb_bytes) / float(len(thumb_bytes)) if thumb_bytes else 0.0
        if img.width > max(320, int(max_width)):
            nh = max(1, int(round(img.height * (max_width / float(img.width)))))
            img = img.resize((max_width, nh), Image.LANCZOS)
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=max(35, min(95, int(jpeg_quality))))
        return base64.b64encode(out.getvalue()).decode("ascii"), thumb_bytes, luma


def thumb_diff(prev: Optional[bytes], curr: bytes) -> float:
    if prev is None or len(prev) != len(curr) or not curr:
        return 1.0
    return sum(abs(a - b) for a, b in zip(prev, curr)) / (255.0 * len(curr))


class QtScreenCapturer:
    backend_label = "Windows Capture" if sys.platform == "win32" else "X11 Capture"
    requires_main_thread = True
    can_reauthorize = False

    def has_session(self) -> bool:
        return True

    def auth_badge(self, _has_token: bool) -> str:
        return "ready"

    def capture_jpeg(self, **_kw) -> bytes:
        from PyQt5.QtCore import QBuffer, QByteArray, QIODevice
        from PyQt5.QtWidgets import QApplication

        screens = QApplication.screens()
        if not screens:
            raise RuntimeError("No display found.")
        idx = max(0, min(len(screens) - 1, int(_kw.get("screen_idx", 0))))
        pm = screens[idx].grabWindow(0)
        if pm.isNull():
            raise RuntimeError("Empty screenshot returned.")
        ba = QByteArray()
        qbuf = QBuffer(ba)
        qbuf.open(QIODevice.WriteOnly)
        pm.save(qbuf, "JPEG", 86)
        qbuf.close()
        return bytes(ba)

    def close(self) -> None:
        pass


class MacOSScreenCapturer:
    backend_label = "macOS screencapture"
    requires_main_thread = False
    can_reauthorize = False

    def has_session(self) -> bool:
        return True

    def auth_badge(self, _has_token: bool) -> str:
        return "Screen Recording perm"

    def capture_jpeg(self, **kw) -> bytes:
        fd, name = tempfile.mkstemp(prefix="chibi_roast_", suffix=".jpg")
        os.close(fd)
        tmp = Path(name)
        try:
            cmd = ["/usr/sbin/screencapture", "-x", "-t", "jpg", "-D", str(max(1, int(kw.get("screen_idx", 0)) + 1)), str(tmp)]
            proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=12)
            if proc.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
                proc = subprocess.run(["/usr/sbin/screencapture", "-x", "-t", "jpg", str(tmp)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=12)
            if proc.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
                raise RuntimeError("macOS capture failed. Enable Screen Recording permission in System Settings.")
            return tmp.read_bytes()
        finally:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass

    def close(self) -> None:
        pass


class PipeWireScreenCapturer:
    backend_label = "Wayland PipeWire"
    requires_main_thread = False
    can_reauthorize = True

    PORTAL_DEST = "org.freedesktop.portal.Desktop"
    PORTAL_PATH = "/org/freedesktop/portal/desktop"
    SCREENCAST_IFACE = "org.freedesktop.portal.ScreenCast"
    REQUEST_IFACE = "org.freedesktop.portal.Request"
    SESSION_IFACE = "org.freedesktop.portal.Session"

    def __init__(self, on_restore_token: Optional[Callable[[str], None]] = None) -> None:
        self._on_restore_token = on_restore_token
        self._lock = threading.Lock()
        self._conn = None
        self._session_handle: Optional[str] = None
        self._node_id: Optional[int] = None
        self._gi_loaded = False

    def _ensure_gi(self) -> None:
        if self._gi_loaded:
            return
        import gi

        gi.require_version("GLib", "2.0")
        gi.require_version("Gio", "2.0")
        gi.require_version("Gst", "1.0")
        from gi.repository import Gio, GLib, Gst

        self._GLib, self._Gio, self._Gst = GLib, Gio, Gst
        Gst.init(None)
        self._gi_loaded = True

    def has_session(self) -> bool:
        return bool(self._session_handle and self._node_id is not None)

    def auth_badge(self, has_token: bool) -> str:
        return "connected" if self.has_session() else ("saved token" if has_token else "needs auth")

    def _request(self, conn, ctx, method: str, params, token: str, timeout_s: float = 90.0) -> Tuple[int, Dict[str, Any]]:
        GLib, Gio = self._GLib, self._Gio
        sender = str(conn.get_unique_name()).lstrip(":").replace(".", "_")
        expected = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
        loop = GLib.MainLoop.new(ctx, False)
        out: Dict[str, Any] = {"done": False, "code": -1, "results": {}}

        def cb(_c, _s, _p, _i, _sig, params_v):
            code, res = params_v.unpack()
            out.update(done=True, code=int(code), results=dict(res or {}))
            loop.quit()

        sub = conn.signal_subscribe(self.PORTAL_DEST, self.REQUEST_IFACE, "Response", expected, None, Gio.DBusSignalFlags.NONE, cb)
        tid = GLib.timeout_add(int(timeout_s * 1000), lambda: (loop.quit(), False)[1])
        try:
            res = conn.call_sync(self.PORTAL_DEST, self.PORTAL_PATH, self.SCREENCAST_IFACE, method, params, GLib.VariantType("(o)"), Gio.DBusCallFlags.NONE, -1, None)
            actual = res.unpack()[0]
            if actual != expected and not out["done"]:
                conn.signal_unsubscribe(sub)
                sub = conn.signal_subscribe(self.PORTAL_DEST, self.REQUEST_IFACE, "Response", actual, None, Gio.DBusSignalFlags.NONE, cb)
            if not out["done"]:
                loop.run()
        finally:
            try:
                GLib.source_remove(tid)
            except Exception:
                pass
            try:
                conn.signal_unsubscribe(sub)
            except Exception:
                pass
        if not out["done"]:
            raise RuntimeError("Timed out waiting for ScreenCast portal response.")
        return out["code"], out["results"]

    def _close_locked(self) -> None:
        conn, sess = self._conn, self._session_handle
        self._conn = self._session_handle = self._node_id = None
        if conn is not None:
            if sess:
                try:
                    conn.call_sync(self.PORTAL_DEST, sess, self.SESSION_IFACE, "Close", None, None, self._Gio.DBusCallFlags.NONE, 3000, None)
                except Exception:
                    pass
            try:
                conn.close_sync(None)
            except Exception:
                pass

    def capture_jpeg(self, restore_token: str = "", **_kw) -> bytes:
        with self._lock:
            self._ensure_gi()
            GLib, Gio, Gst = self._GLib, self._Gio, self._Gst
            if not self.has_session():
                ctx = GLib.MainContext.new()
                ctx.push_thread_default()
                try:
                    addr = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
                    conn = Gio.DBusConnection.new_for_address_sync(addr, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
                    t1, st = f"r_{uuid.uuid4().hex[:10]}", f"s_{uuid.uuid4().hex[:10]}"
                    code, r1 = self._request(conn, ctx, "CreateSession", GLib.Variant("(a{sv})", ({"handle_token": GLib.Variant("s", t1), "session_handle_token": GLib.Variant("s", st)},)), t1, 30.0)
                    if code != 0:
                        conn.close_sync(None)
                        raise RuntimeError("CreateSession failed.")
                    sess = str(r1["session_handle"])
                    t2 = f"sel_{uuid.uuid4().hex[:10]}"
                    opts = {"handle_token": GLib.Variant("s", t2), "types": GLib.Variant("u", 3), "multiple": GLib.Variant("b", False), "cursor_mode": GLib.Variant("u", 1), "persist_mode": GLib.Variant("u", 2)}
                    if restore_token:
                        opts["restore_token"] = GLib.Variant("s", restore_token)
                    code, _ = self._request(conn, ctx, "SelectSources", GLib.Variant("(oa{sv})", (sess, opts)), t2, 30.0)
                    if code != 0:
                        conn.close_sync(None)
                        raise RuntimeError("SelectSources cancelled.")
                    t3 = f"st_{uuid.uuid4().hex[:10]}"
                    code, r3 = self._request(conn, ctx, "Start", GLib.Variant("(osa{sv})", (sess, "", {"handle_token": GLib.Variant("s", t3)})), t3, 120.0)
                    if code != 0 or not (r3.get("streams") or []):
                        conn.close_sync(None)
                        raise RuntimeError("Screen sharing cancelled.")
                    new_tok = str(r3.get("restore_token") or "").strip()
                    if new_tok and new_tok != restore_token and self._on_restore_token:
                        self._on_restore_token(new_tok)
                    self._conn, self._session_handle, self._node_id = conn, sess, int(r3["streams"][0][0])
                finally:
                    ctx.pop_thread_default()

            res_v, fd_list = self._conn.call_with_unix_fd_list_sync(self.PORTAL_DEST, self.PORTAL_PATH, self.SCREENCAST_IFACE, "OpenPipeWireRemote", GLib.Variant("(oa{sv})", (self._session_handle, {})), GLib.VariantType("(h)"), Gio.DBusCallFlags.NONE, 10000, None, None)
            pw_fd = int(fd_list.get(int(res_v.unpack()[0])))
            pipe = Gst.parse_launch(f"pipewiresrc fd={pw_fd} path={self._node_id} do-timestamp=true ! videoconvert ! jpegenc quality=86 ! appsink name=sink emit-signals=false max-buffers=1 drop=true sync=false")
            sink, bus = pipe.get_by_name("sink"), pipe.get_bus()
            try:
                pipe.set_state(Gst.State.PLAYING)
                deadline = time.monotonic() + 6.0
                while time.monotonic() < deadline:
                    msg = bus.pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS)
                    if msg is not None:
                        raise RuntimeError("PipeWire stream error.")
                    sample = sink.emit("try-pull-sample", int(0.4 * Gst.SECOND))
                    if sample is not None:
                        buf = sample.get_buffer()
                        if buf is not None and buf.get_size() > 0:
                            return bytes(buf.extract_dup(0, buf.get_size()))
                raise RuntimeError("Timed out waiting for PipeWire frame.")
            finally:
                pipe.set_state(Gst.State.NULL)

    def close(self) -> None:
        with self._lock:
            self._close_locked()


def create_screen_capturer(on_restore_token: Optional[Callable[[str], None]] = None):
    if sys.platform == "darwin":
        return MacOSScreenCapturer()
    if sys.platform.startswith("linux") and os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
        return PipeWireScreenCapturer(on_restore_token=on_restore_token)
    return QtScreenCapturer()


def _build_system_prompt(manifest: CharacterManifest, peer: Optional[PeerSnapshot]) -> str:
    peer_block = ""
    if peer is not None:
        peer_block = (
            f"\nCo-host companion on screen: {peer.display_name} ({peer.personality or 'friendly desktop buddy'}). "
            "Include a short natural reply in `peer_line` and `peer_state`, and optionally a `followup` comeback."
        )
    return (
        f"You are writing lively, in-character desktop-pet commentary for {manifest.display_name}.\n"
        f"Personality: {manifest.personality}\n"
        f"Speech style: {manifest.speech_style}\n"
        f"{peer_block}\n"
        "Privacy rules:\n"
        "- Comment only on the general activity, app type, mood, or playful visual theme.\n"
        "- NEVER quote passwords, API keys, tokens, emails, phone numbers, URLs, or private chat text.\n"
        "Output ONLY one valid JSON object (no markdown fences) with keys:\n"
        "- topic: 4-12 words describing what the user is doing\n"
        "- line: natural comment (can be a punchy quip or 1-2 short sentences)\n"
        f"- state: one of {', '.join(ROAST_STATES)}\n"
        "- peer_line: optional reply from companion (\"\" if solo)\n"
        f"- peer_state: one of {', '.join(ROAST_STATES)}\n"
        "- followup: optional short closing quip (\"\" if unnecessary)\n"
        f"- fx: one of {', '.join(FX_TYPES)}"
    )


class ScreenRoaster:
    def __init__(
        self,
        manifest: CharacterManifest,
        on_result: Callable[[RoastResult], None],
        on_status: Callable[[str], None],
        get_peer: Callable[[], Optional[PeerSnapshot]],
    ) -> None:
        self.manifest = manifest
        self._on_result = on_result
        self._on_status = on_status
        self._get_peer = get_peer
        self._capturer = create_screen_capturer(on_restore_token=self._save_restore_token)
        self.memory = PetMemory(CONFIG_ROOT / f"memory_{manifest.id}.json", default_lore=manifest.lore)
        self.memory.ensure_file()
        self._cfg = load_roaster_config()
        self._busy = False
        self._lock = threading.Lock()
        self._elapsed = 0.0
        self._last_thumb: Optional[bytes] = None
        self.last_status = "off"

    def reload_config(self) -> Dict[str, Any]:
        self._cfg = load_roaster_config()
        return self._cfg

    def _save_restore_token(self, token: str) -> None:
        cfg = load_roaster_config()
        cfg["restore_token"] = token
        save_roaster_config(cfg)
        self._cfg = cfg

    @property
    def enabled(self) -> bool:
        return bool(self._cfg.get("enabled", False))

    @property
    def backend_label(self) -> str:
        return str(self._capturer.backend_label)

    @property
    def can_reauthorize(self) -> bool:
        return bool(self._capturer.can_reauthorize)

    def has_ready_config(self) -> bool:
        cfg = self.reload_config()
        return bool(str(cfg.get("base_url") or "").strip() and str(cfg.get("model") or "").strip() and get_api_key(cfg))

    def set_enabled(self, enabled: bool) -> None:
        cfg = load_roaster_config()
        cfg["enabled"] = bool(enabled)
        save_roaster_config(cfg)
        self._cfg = cfg
        self._elapsed = 0.0

    def tick(self, dt: float, allow_auto: bool = True, screen_idx: int = 0) -> None:
        if not self.enabled or not allow_auto:
            return
        self._elapsed += dt
        if self._elapsed >= max(30, int(self._cfg.get("interval_seconds", 300))):
            self._elapsed = 0.0
            self.trigger_now(manual=False, screen_idx=screen_idx)

    def compact_memory(self, manual: bool = True) -> None:
        def _run() -> None:
            try:
                cfg = self.reload_config()
                key = get_api_key(cfg)
                if not key:
                    if manual:
                        self._on_status("Set api_key in roaster_config.json first.")
                    return
                ok, msg = self.memory.compact(cfg, key, force=manual)
                if manual and msg:
                    self._on_status(msg)
            except Exception as exc:
                if manual:
                    self._on_status(f"Compaction failed: {exc}")

        threading.Thread(target=_run, daemon=True, name="chibi-memory-compact").start()

    def trigger_now(self, manual: bool = True, screen_idx: int = 0) -> bool:
        with self._lock:
            if self._busy:
                if manual:
                    self._on_status("Still looking at the last screenshot~")
                return False
            self._busy = True
        self._elapsed = 0.0
        cfg = self.reload_config()
        if not (str(cfg.get("base_url") or "").strip() and str(cfg.get("model") or "").strip() and get_api_key(cfg)):
            with self._lock:
                self._busy = False
            if manual:
                self._on_status(f"Configure base_url, model, and api_key in {ROASTER_CONFIG_PATH}")
            return False

        pre_cap: Optional[bytes] = None
        if self._capturer.requires_main_thread:
            try:
                pre_cap = self._capturer.capture_jpeg(screen_idx=screen_idx)
            except Exception as exc:
                with self._lock:
                    self._busy = False
                if manual:
                    self._on_status(f"Capture failed: {exc}")
                return False

        peer = self._get_peer()
        threading.Thread(target=self._run, args=(manual, cfg, screen_idx, pre_cap, peer), daemon=True).start()
        return True

    def _run(self, manual: bool, cfg: Dict[str, Any], screen_idx: int, pre_cap: Optional[bytes], peer: Optional[PeerSnapshot]) -> None:
        try:
            raw = pre_cap if pre_cap is not None else self._capturer.capture_jpeg(restore_token=str(cfg.get("restore_token") or ""), screen_idx=screen_idx)
            b64, thumb, luma = prepare_image_and_thumb(raw, int(cfg.get("max_image_width", 1280)), int(cfg.get("jpeg_quality", 72)))
            if luma < 1.5 and not manual:
                return
            if not manual and thumb_diff(self._last_thumb, thumb) < float(cfg.get("diff_threshold", 0.025)):
                return
            self._last_thumb = thumb

            mem_on = bool(cfg.get("memory_enabled", True))
            mem_block = self.memory.build_prompt_block(int(cfg.get("memory_inject_recent", 5))) if mem_on else ""
            user_text = "React to what is on the user's screen right now in character."
            if mem_block:
                user_text = f"{mem_block}\n\n{user_text}"

            payload: Dict[str, Any] = {
                "model": str(cfg["model"]).strip(),
                "messages": [
                    {"role": "system", "content": _build_system_prompt(self.manifest, peer)},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_text},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                        ],
                    },
                ],
                "max_tokens": max(128, int(cfg.get("max_tokens", 1024))),
                "temperature": float(cfg.get("temperature", 0.85)),
            }
            if isinstance(cfg.get("chat_template_kwargs"), dict) and cfg["chat_template_kwargs"]:
                payload["chat_template_kwargs"] = cfg["chat_template_kwargs"]
            t0 = time.monotonic()
            data = post_chat_completions(str(cfg["base_url"]).strip(), get_api_key(cfg), payload, timeout_s=int(cfg.get("timeout_seconds", 35)))
            elapsed = time.monotonic() - t0
            content = str(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            if not content:
                raise RuntimeError("Empty response (try increasing max_tokens).")
            res = parse_roast_response(content, peer_id=peer.pet_id if peer else "")
            res.elapsed_s = elapsed
            self.last_status = f"ok ({elapsed:.1f}s)"
            self._on_result(res)
            if mem_on:
                n = self.memory.record(res.topic, self.manifest.display_name, res.line, res.peer_line)
                if n >= int(cfg.get("memory_compact_trigger", 12)):
                    self.compact_memory(manual=False)
        except Exception as exc:
            self.last_status = f"err: {str(exc)[:24]}"
            if manual:
                self._on_status(f"Roast error: {exc}")
        finally:
            with self._lock:
                self._busy = False

    def close(self) -> None:
        self._capturer.close()
