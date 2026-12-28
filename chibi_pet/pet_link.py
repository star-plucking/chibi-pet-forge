"""Localhost UDP/JSON multi-pet IPC bus (strictly 127.0.0.1 loopback)."""

from __future__ import annotations

import json
import os
import socket
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

CONFIG_ROOT = Path.home() / ".config" / "chibi_pet_forge"
PEERS_DIR = CONFIG_ROOT / "peers"
HEARTBEAT_INTERVAL = 0.30
REGISTRY_WRITE_INTERVAL = 1.4
PEER_TTL_SECONDS = 3.5


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return ctypes.get_last_error() == 5
        try:
            exit_code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return True
            return exit_code.value == STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


@dataclass
class PeerSnapshot:
    pet_id: str
    display_name: str
    pid: int
    port: int
    screen: int = 0
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    center_x: float = 0.0
    floor_y: float = 0.0
    sprite_size: int = 160
    state: str = "idle"
    facing_right: bool = False
    pomo_mode: Optional[str] = None
    pomo_remaining: float = 0.0
    personality: str = ""
    ts: float = 0.0
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pet_id": self.pet_id,
            "display_name": self.display_name,
            "pid": self.pid,
            "port": self.port,
            "screen": self.screen,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "w": round(self.w, 1),
            "h": round(self.h, 1),
            "center_x": round(self.center_x, 1),
            "floor_y": round(self.floor_y, 1),
            "sprite_size": self.sprite_size,
            "state": self.state,
            "facing_right": self.facing_right,
            "pomo_mode": self.pomo_mode,
            "pomo_remaining": round(self.pomo_remaining, 1),
            "personality": self.personality,
            "ts": self.ts,
            "extra": self.extra,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "PeerSnapshot":
        return cls(
            pet_id=str(d.get("pet_id", "")),
            display_name=str(d.get("display_name", "")),
            pid=int(d.get("pid", 0)),
            port=int(d.get("port", 0)),
            screen=int(d.get("screen", 0)),
            x=float(d.get("x", 0.0)),
            y=float(d.get("y", 0.0)),
            w=float(d.get("w", 0.0)),
            h=float(d.get("h", 0.0)),
            center_x=float(d.get("center_x", 0.0)),
            floor_y=float(d.get("floor_y", 0.0)),
            sprite_size=int(d.get("sprite_size", 160)),
            state=str(d.get("state", "idle")),
            facing_right=bool(d.get("facing_right", False)),
            pomo_mode=d.get("pomo_mode"),
            pomo_remaining=float(d.get("pomo_remaining", 0.0)),
            personality=str(d.get("personality", "")),
            ts=float(d.get("ts", 0.0)),
            extra=dict(d.get("extra", {}) or {}),
        )


class PetLink:
    """Non-blocking localhost UDP bus enabling any number of pets to interact."""

    def __init__(
        self,
        pet_id: str,
        display_name: str,
        on_event: Optional[Callable[[str, str, Dict[str, Any]], None]] = None,
    ) -> None:
        self.pet_id = pet_id
        self.display_name = display_name
        self.pid = os.getpid()
        self.on_event = on_event

        PEERS_DIR.mkdir(parents=True, exist_ok=True)
        self.peer_file = PEERS_DIR / f"{self.pet_id}.json"

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.setblocking(False)
        self.port = int(self.sock.getsockname()[1])

        self.peers: Dict[str, PeerSnapshot] = {}
        self._last_scan = 0.0
        self._last_beacon = 0.0
        self._last_write = 0.0
        self._seq = 0
        self._closed = False

    def _write_peer_file(self, snap: PeerSnapshot) -> None:
        try:
            tmp = self.peer_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(snap.to_dict(), ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.peer_file)
        except Exception:
            pass

    def _scan_registry(self, now: float) -> None:
        if now - self._last_scan < 0.8:
            return
        self._last_scan = now
        if not PEERS_DIR.exists():
            return
        for f in PEERS_DIR.glob("*.json"):
            try:
                snap = PeerSnapshot.from_dict(json.loads(f.read_text(encoding="utf-8")))
            except Exception:
                continue
            if not snap.pet_id or snap.pet_id == self.pet_id or snap.port <= 0:
                continue
            if (now - snap.ts > PEER_TTL_SECONDS) or (not pid_alive(snap.pid)):
                if not pid_alive(snap.pid):
                    try:
                        f.unlink(missing_ok=True)
                    except OSError:
                        pass
                continue
            prev = self.peers.get(snap.pet_id)
            if prev is None or snap.ts >= prev.ts:
                self.peers[snap.pet_id] = snap
        for key in list(self.peers.keys()):
            p = self.peers[key]
            if (now - p.ts > PEER_TTL_SECONDS) or (not pid_alive(p.pid)):
                self.peers.pop(key, None)

    def _send_raw(self, port: int, payload: Dict[str, Any]) -> None:
        if self._closed or port <= 0:
            return
        try:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            if len(raw) <= 60000:
                self.sock.sendto(raw, ("127.0.0.1", port))
        except Exception:
            pass

    def send_event(
        self,
        kind: str,
        to_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> int:
        self._seq += 1
        msg = {
            "type": "event",
            "seq": self._seq,
            "from": self.pet_id,
            "to": to_id or "*",
            "kind": kind,
            "payload": payload or {},
            "ts": time.time(),
        }
        targets = (
            [self.peers[to_id]] if (to_id and to_id in self.peers) else list(self.peers.values())
        )
        for peer in targets:
            self._send_raw(peer.port, msg)
        return len(targets)

    def poll(self, make_snapshot: Callable[[], PeerSnapshot], force_beacon: bool = False) -> None:
        """Drain events on every poll, but only build a snapshot when publishing it."""
        if self._closed:
            return
        now = time.time()
        for _ in range(64):
            try:
                raw, _ = self.sock.recvfrom(65535)
            except BlockingIOError:
                break
            except Exception:
                break
            try:
                msg = json.loads(raw.decode("utf-8"))
            except Exception:
                continue
            mtype = msg.get("type")
            sender = str(msg.get("from", ""))
            if not sender or sender == self.pet_id:
                continue
            if mtype == "beacon":
                snap = PeerSnapshot.from_dict(msg.get("snapshot", {}))
                if snap.pet_id and snap.port > 0:
                    snap.ts = now
                    self.peers[snap.pet_id] = snap
            elif mtype == "bye":
                self.peers.pop(sender, None)
            elif mtype == "event" and self.on_event is not None:
                target = str(msg.get("to", "*"))
                if target in ("*", self.pet_id):
                    try:
                        self.on_event(str(msg.get("kind", "")), sender, dict(msg.get("payload") or {}))
                    except Exception as exc:
                        print(f"[PetLink:{self.pet_id}] event error: {exc}")

        self._scan_registry(now)
        write_due = force_beacon or now - self._last_write >= REGISTRY_WRITE_INTERVAL
        beacon_due = force_beacon or now - self._last_beacon >= HEARTBEAT_INTERVAL
        if not write_due and not beacon_due:
            return
        my_snapshot = make_snapshot()
        my_snapshot.pet_id = self.pet_id
        my_snapshot.display_name = self.display_name
        my_snapshot.pid = self.pid
        my_snapshot.port = self.port
        my_snapshot.ts = now

        if write_due:
            self._last_write = now
            self._write_peer_file(my_snapshot)
        if beacon_due:
            self._last_beacon = now
            packet = {"type": "beacon", "from": self.pet_id, "snapshot": my_snapshot.to_dict(), "ts": now}
            for peer in list(self.peers.values()):
                self._send_raw(peer.port, packet)

    def all_peers(self) -> List[PeerSnapshot]:
        now = time.time()
        return [
            p for p in list(self.peers.values())
            if (now - p.ts <= PEER_TTL_SECONDS) and pid_alive(p.pid)
        ]

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        msg = {"type": "bye", "from": self.pet_id, "ts": time.time()}
        for peer in list(self.peers.values()):
            self._send_raw(peer.port, msg)
        try:
            self.peer_file.unlink(missing_ok=True)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass
