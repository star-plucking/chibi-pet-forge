"""Persistent 0600 JSON memory store with immutable lore and LLM summary compaction."""

from __future__ import annotations

import datetime
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def post_chat_completions(
    base_url: str,
    api_key: str,
    payload: Dict[str, Any],
    timeout_s: int = 35,
) -> Dict[str, Any]:
    url = f"{base_url.rstrip('/')}/chat/completions"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace").strip().replace("\n", " ")[:140]
        except Exception:
            pass
        if exc.code in (401, 403):
            raise RuntimeError(f"API auth failed (HTTP {exc.code}); check api_key.") from exc
        raise RuntimeError(f"LLM endpoint returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network request failed: {exc.reason}") from exc


def _empty_memory(lore: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "lore": list(lore or []),
        "summary": "",
        "recent": [],
        "total_roasts": 0,
        "next_id": 1,
        "last_compact_at": "",
        "compact_count": 0,
    }


def _now_label() -> str:
    return datetime.datetime.now().strftime("%m-%d %H:%M")


def _clean_line(text: Any, max_len: int = 140) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return (s[: max_len - 1].rstrip() + "…") if len(s) > max_len else s


class PetMemory:
    """Thread-safe memory store keeping lore separate from compactable screen-roast history."""

    def __init__(self, path: Path, default_lore: Optional[List[str]] = None) -> None:
        self.path = path
        self.default_lore = list(default_lore or [])
        self._lock = threading.Lock()
        self._compact_lock = threading.Lock()
        self._generation = 0
        self._data: Dict[str, Any] = self._load_locked()

    def _load_locked(self) -> Dict[str, Any]:
        data = _empty_memory(self.default_lore)
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data.update(loaded)
                    if not isinstance(data.get("recent"), list):
                        data["recent"] = []
                    if not isinstance(data.get("lore"), list) or (not data["lore"] and self.default_lore):
                        data["lore"] = list(self.default_lore)
            except Exception:
                pass
        return data

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.path)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def ensure_file(self) -> None:
        with self._lock:
            if not self.path.exists():
                self._save_locked()

    def record(self, topic: str, speaker: str, line: str, reply: str = "") -> int:
        with self._lock:
            eid = int(self._data.get("next_id", 1))
            self._data["recent"].append(
                {
                    "id": eid,
                    "ts": _now_label(),
                    "topic": _clean_line(topic, 48),
                    "speaker": _clean_line(speaker, 24),
                    "line": _clean_line(line, 140),
                    "reply": _clean_line(reply, 140),
                }
            )
            self._data["next_id"] = eid + 1
            self._data["total_roasts"] = int(self._data.get("total_roasts", 0)) + 1
            self._save_locked()
            return len(self._data["recent"])

    def build_prompt_block(self, max_recent_inject: int = 5) -> str:
        with self._lock:
            lore = [str(x).strip() for x in (self._data.get("lore") or []) if str(x).strip()]
            summary = str(self._data.get("summary") or "").strip()
            recent = list(self._data.get("recent") or [])[-max(1, int(max_recent_inject)) :]
        if not lore and not summary and not recent:
            return ""
        parts = ["[MEMORY CONTEXT — weave in naturally; never recite verbatim]"]
        if lore:
            parts.append("Character backstory:")
            for item in lore:
                parts.append(f"- {item}")
        if summary:
            parts.append(f"Summary of past screen sessions: {summary}")
        if recent:
            parts.append("Recent remarks:")
            for e in recent:
                row = f"- [{e.get('ts', '')}] {e.get('topic') or 'screen'} | {e.get('speaker', 'pet')}: {e.get('line', '')}"
                if e.get("reply"):
                    row += f" | reply: {e['reply']}"
                parts.append(row)
        return "\n".join(parts)

    def compact(self, cfg: Dict[str, Any], api_key: str, force: bool = False) -> Tuple[bool, str]:
        if not self._compact_lock.acquire(blocking=False):
            return False, "Memory compaction is already running."
        try:
            with self._lock:
                recent = list(self._data.get("recent") or [])
                old_summary = str(self._data.get("summary") or "").strip()
                gen = self._generation
                trigger = max(4, int(cfg.get("memory_compact_trigger", 12)))
                keep_tail = max(0, int(cfg.get("memory_keep_recent", 4)))
                if force:
                    if not recent:
                        return False, "No recent memory entries to compact."
                    to_compact = recent
                else:
                    if len(recent) < trigger:
                        return False, ""
                    cut = max(1, len(recent) - min(keep_tail, len(recent) - 1))
                    to_compact = recent[:cut]
                cut_max_id = max(int(e.get("id", 0)) for e in to_compact)

            base_url = str(cfg.get("base_url") or "").strip().rstrip("/")
            model = str(cfg.get("memory_model") or cfg.get("model") or "").strip()
            if not base_url or not model:
                raise RuntimeError("Configure base_url and model/memory_model first.")

            lines = [
                f"- [{e.get('ts', '')}] {e.get('topic') or 'screen'} | {e.get('speaker', 'pet')}: {e.get('line', '')}"
                + (f" / {e['reply']}" if e.get("reply") else "")
                for e in to_compact
            ]
            payload = {
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Merge the previous desktop-pet summary with the recent log entries into one concise "
                            "plain-text summary (under 180 words / 300 CJK chars). Keep recurring work themes, "
                            "habits, and playful running jokes; strip any literal credentials, emails, phones, URLs, "
                            "or private message text. Reply with plain summary text only."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Previous summary:\n{old_summary or '(none)'}\n\nRecent entries:\n" + "\n".join(lines),
                    },
                ],
                "max_tokens": max(512, int(cfg.get("memory_max_tokens", 2048))),
            }
            t0 = time.monotonic()
            data = post_chat_completions(base_url, api_key, payload, timeout_s=int(cfg.get("timeout_seconds", 35)))
            elapsed = time.monotonic() - t0
            raw = str(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
            cleaned = re.sub(r"^```(?:text|markdown)?\s*|\s*```$", "", cleaned, flags=re.I | re.S).strip()
            if not cleaned:
                raise RuntimeError("Memory model returned an empty summary.")
            max_chars = max(160, int(cfg.get("memory_max_summary_chars", 400)))
            if len(cleaned) > max_chars:
                cleaned = cleaned[: max_chars - 1].rstrip() + "…"

            with self._lock:
                if self._generation != gen:
                    return False, "Memory was cleared while compacting; skipped."
                self._data["summary"] = cleaned
                self._data["recent"] = [e for e in self._data["recent"] if int(e.get("id", 0)) > cut_max_id]
                self._data["last_compact_at"] = _now_label()
                self._data["compact_count"] = int(self._data.get("compact_count", 0)) + 1
                self._save_locked()
            return True, f"Compacted {len(to_compact)} entries in {elapsed:.1f}s ({len(cleaned)} chars)."
        finally:
            self._compact_lock.release()

    def clear(self) -> None:
        with self._lock:
            self._generation += 1
            lore = list(self._data.get("lore") or self.default_lore)
            self._data = _empty_memory(lore)
            self._save_locked()

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "lore_count": len(self._data.get("lore") or []),
                "summary_chars": len(str(self._data.get("summary") or "").strip()),
                "recent_count": len(self._data.get("recent") or []),
                "total_roasts": int(self._data.get("total_roasts", 0)),
                "compact_count": int(self._data.get("compact_count", 0)),
            }

    def format_preview(self) -> str:
        with self._lock:
            lore = self._data.get("lore") or []
            summary = str(self._data.get("summary") or "").strip()
            recent = list(self._data.get("recent") or [])
            total = int(self._data.get("total_roasts", 0))
            compacts = int(self._data.get("compact_count", 0))
        out = [f"File: {self.path}", f"Lore: {len(lore)} | Roasts: {total} | Compactions: {compacts}", "", "[Lore]"]
        out.extend([f"- {x}" for x in lore] or ["(none)"])
        out.extend(["", "[Summary]", summary or "(none)", "", f"[Recent ({len(recent)})]"])
        for e in recent[-10:]:
            out.append(f"[{e.get('ts', '')}] {e.get('topic', '')}: {e.get('line', '')}")
        return "\n".join(out)
