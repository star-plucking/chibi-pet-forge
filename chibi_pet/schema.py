"""Character pack manifest schema, standard pose catalog, and smart fallbacks."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple

STANDARD_POSES: Dict[str, Dict[str, Any]] = {
    "idle_1": {
        "height": 428,
        "group": "core",
        "prompt": "Standing full-body front-facing relaxed neutral pose, gentle calm expression, hands lightly resting in front.",
    },
    "idle_2": {
        "height": 428,
        "group": "core",
        "prompt": "Identical standing full-body pose to idle_1, eyes gently closed mid-blink, serene soft smile.",
    },
    "wave": {
        "height": 428,
        "group": "core",
        "prompt": "Standing full-body cheerful greeting pose raising one hand in a friendly wave, bright warm smile.",
    },
    "happy_1": {
        "height": 428,
        "group": "core",
        "prompt": "Standing full-body joyful pose with sparkling happy eyes, slight bounce, hands clasped near chest.",
    },
    "happy_2": {
        "height": 432,
        "group": "standard",
        "prompt": "Standing full-body excited joyful pose with eyes curved in happy laughter, slight hop and lifted arms.",
    },
    "walk_1": {
        "height": 428,
        "group": "standard",
        "prompt": "Full-body side-three-quarter walking pose facing slightly left, left foot stepping forward, arms swinging gently.",
    },
    "walk_2": {
        "height": 428,
        "group": "standard",
        "prompt": "Full-body side-three-quarter walking pose facing slightly left, right foot stepping forward, opposite arm swing.",
    },
    "drag_1": {
        "height": 428,
        "group": "standard",
        "prompt": "Full-body lifted pose as if gently picked up by the collar, legs dangling, surprised cute expression.",
    },
    "drag_2": {
        "height": 430,
        "group": "full",
        "prompt": "Full-body lifted dangling pose swinging slightly sideways, tiny playful flailing hands.",
    },
    "sleep_1": {
        "height": 392,
        "group": "standard",
        "prompt": "Cozy curled or seated full-body napping pose, eyes peacefully closed, relaxed sleepy smile.",
    },
    "sleep_2": {
        "height": 392,
        "group": "full",
        "prompt": "Cozy sleeping pose matching sleep_1 with slightly deeper peaceful breathing posture.",
    },
    "cry_1": {
        "height": 426,
        "group": "standard",
        "prompt": "Standing full-body pouty teary-eyed pose, hands near eyes, cute comical sniffle expression.",
    },
    "cry_2": {
        "height": 426,
        "group": "full",
        "prompt": "Comical crying pose matching cry_1 with shoulders slightly hunched and extra dramatic squint.",
    },
    "eat": {
        "height": 428,
        "group": "standard",
        "prompt": "Standing full-body pose happily nibbling a cute signature snack held in both hands, rosy cheeks.",
    },
    "tea": {
        "height": 428,
        "group": "standard",
        "prompt": "Relaxed full-body pose holding a warm ceramic teacup with both hands, cozy satisfied expression.",
    },
    "cheer": {
        "height": 432,
        "group": "standard",
        "prompt": "Energetic full-body cheering pose raising one or both fists high with an encouraging confident grin.",
    },
    "watch_1": {
        "height": 396,
        "group": "standard",
        "prompt": "Cute seated or crouched full-body pose resting chin in hands while curiously watching the user work.",
    },
    "watch_2": {
        "height": 396,
        "group": "full",
        "prompt": "Identical seated chin-in-hands pose to watch_1, eyes gently closed mid-blink.",
    },
    "dizzy": {
        "height": 400,
        "group": "full",
        "prompt": "Comical dizzy pose sitting slightly slumped with swirl/spiral eyes and wavy confused mouth.",
    },
    "peek_edge": {
        "height": 420,
        "group": "full",
        "prompt": "Playful peeking pose looking sideways from the right edge of the frame as if peering past a monitor border, curious grin.",
    },
    "typing": {
        "height": 400,
        "group": "core",
        "prompt": "Cute seated full-body pose facing slightly left, focused and playfully typing on a compact slate-gray laptop on lap.",
    },
    "facepalm": {
        "height": 428,
        "group": "standard",
        "prompt": "Standing full-body exasperated cute facepalm pose, one hand pressed to forehead, the other on hip, half-closed deadpan eyes.",
    },
    "shock": {
        "height": 428,
        "group": "standard",
        "prompt": "Standing full-body startled pose leaning slightly back, hands raised beside cheeks, wide-open eyes and tiny O mouth.",
    },
    "pout": {
        "height": 428,
        "group": "full",
        "prompt": "Standing full-body tsundere pout pose with arms crossed, puffed rosy cheeks, sideways glance.",
    },
}

POSE_PRESETS: Dict[str, List[str]] = {
    "mini": ["idle_1", "wave", "happy_1", "typing"],
    "standard": [
        "idle_1", "idle_2", "wave", "happy_1", "happy_2",
        "walk_1", "walk_2", "drag_1", "sleep_1", "cry_1",
        "eat", "tea", "cheer", "watch_1", "typing", "facepalm", "shock",
    ],
    "full": list(STANDARD_POSES.keys()),
}

FRAME_FALLBACKS: Dict[str, Tuple[str, ...]] = {
    "idle_2": ("idle_1",),
    "walk_1": ("idle_1",),
    "walk_2": ("walk_1", "idle_1"),
    "drag_1": ("shock", "happy_2", "wave", "idle_1"),
    "drag_2": ("drag_1", "wave", "idle_1"),
    "sleep_1": ("idle_2", "idle_1"),
    "sleep_2": ("sleep_1", "idle_2", "idle_1"),
    "happy_1": ("wave", "idle_1"),
    "happy_2": ("happy_1", "wave", "idle_1"),
    "cry_1": ("facepalm", "pout", "idle_2", "idle_1"),
    "cry_2": ("cry_1", "idle_2", "idle_1"),
    "wave": ("happy_1", "idle_1"),
    "eat": ("happy_1", "idle_1"),
    "tea": ("watch_1", "idle_1"),
    "cheer": ("happy_2", "happy_1", "wave", "idle_1"),
    "watch_1": ("typing", "idle_1"),
    "watch_2": ("watch_1", "idle_2", "idle_1"),
    "dizzy": ("shock", "facepalm", "idle_2", "idle_1"),
    "peek_edge": ("wave", "idle_1"),
    "typing": ("watch_1", "idle_1"),
    "facepalm": ("cry_1", "pout", "idle_2", "idle_1"),
    "shock": ("drag_1", "wave", "idle_1"),
    "pout": ("facepalm", "idle_1"),
}

DEFAULT_LINES: Dict[str, List[str]] = {
    "startup": ["Hello! I just moved onto your desktop.", "Ready to hang out while you build!"],
    "greet": ["Hey there! Need a quick break?", "What are we working on today?"],
    "pat": ["Hehe, thanks for the headpat!", "Okay okay, that actually feels nice."],
    "sleep": ["Zzz... waking me up is illegal...", "Time for a quick power nap..."],
    "wake": ["*yawn* Oh! Did I miss anything?", "Back online!"],
    "eat": ["Yum! Best snack ever.", "Nom nom nom!"],
    "tea": ["Warm tea makes debugging 10% calmer.", "Sip sip~"],
    "cheer": ["You got this! Ship it!", "Go go go! One more compile!"],
    "watch": ["Ooh, interesting code...", "I'm keeping an eye on those logs."],
    "typing": ["Hold on, typing my hot take...", "Drafting a patch in my head..."],
    "facepalm": ["Oh no... not that error again.", "Deep breath. Let's check line 1."],
    "shock": ["Whoa!! Did that really just happen?!", "Hold everything!"],
    "pout": ["Hmph. I'm definitely not pouting.", "Fine, I'll stay right here then."],
    "cry": ["Hey! Stop poking me!", "Aww, why so mean..."],
    "dizzy": ["Whoa, the taskbar is spinning...", "Too fast... too fast..."],
    "peek": ["Peek-a-boo!", "Just checking in from the edge~"],
    "idle_chat": ["Everything looks suspiciously quiet...", "Remember to blink once in a while."],
}


def slugify_id(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip().lower()).strip("_-")
    return cleaned or "pet"


@dataclass
class CharacterManifest:
    id: str
    display_name: str
    tagline: str = ""
    visual_description: str = ""
    personality: str = ""
    speech_style: str = ""
    lore: List[str] = field(default_factory=list)
    accent_color: str = "#6C8CFF"
    bubble_bg: str = "#FFF9F5"
    bubble_border: str = "#3F3554"
    bubble_text: str = "#2C233B"
    sprite_size: int = 160
    foot_y: int = 481
    frames_dir: str = "frames"
    lines: Dict[str, List[str]] = field(default_factory=lambda: dict(DEFAULT_LINES))
    flight_enabled: bool = True
    root_dir: Path = field(default_factory=Path)

    @property
    def frames_path(self) -> Path:
        return self.root_dir / self.frames_dir

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "display_name": self.display_name,
            "tagline": self.tagline,
            "visual_description": self.visual_description,
            "personality": self.personality,
            "speech_style": self.speech_style,
            "lore": list(self.lore),
            "theme": {
                "accent_color": self.accent_color,
                "bubble_bg": self.bubble_bg,
                "bubble_border": self.bubble_border,
                "bubble_text": self.bubble_text,
            },
            "sprite": {
                "frames_dir": self.frames_dir,
                "default_size": self.sprite_size,
                "foot_y": self.foot_y,
            },
            "flight_enabled": self.flight_enabled,
            "lines": self.lines,
        }

    def save(self, path: Path | None = None) -> Path:
        out = path or (self.root_dir / "character.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return out


def load_character(target: Path | str) -> CharacterManifest:
    p = Path(target).expanduser().resolve()
    manifest_path = p / "character.json" if p.is_dir() else p
    if not manifest_path.exists():
        raise FileNotFoundError(f"character.json not found at {manifest_path}")
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid character manifest: {manifest_path}")

    theme = raw.get("theme") if isinstance(raw.get("theme"), dict) else {}
    sprite = raw.get("sprite") if isinstance(raw.get("sprite"), dict) else {}
    raw_lines = raw.get("lines") if isinstance(raw.get("lines"), dict) else {}
    merged_lines: Dict[str, List[str]] = {k: list(v) for k, v in DEFAULT_LINES.items()}
    for k, v in raw_lines.items():
        if isinstance(v, list) and v:
            merged_lines[str(k)] = [str(item) for item in v if str(item).strip()]

    cid = slugify_id(str(raw.get("id") or manifest_path.parent.name))
    return CharacterManifest(
        id=cid,
        display_name=str(raw.get("display_name") or cid),
        tagline=str(raw.get("tagline") or ""),
        visual_description=str(raw.get("visual_description") or ""),
        personality=str(raw.get("personality") or "Friendly, curious coding companion."),
        speech_style=str(raw.get("speech_style") or "Playful, concise, natural."),
        lore=[str(x).strip() for x in (raw.get("lore") or []) if str(x).strip()],
        accent_color=str(theme.get("accent_color") or "#6C8CFF"),
        bubble_bg=str(theme.get("bubble_bg") or "#FFF9F5"),
        bubble_border=str(theme.get("bubble_border") or "#3F3554"),
        bubble_text=str(theme.get("bubble_text") or "#2C233B"),
        sprite_size=max(100, min(360, int(sprite.get("default_size", 160)))),
        foot_y=max(360, min(510, int(sprite.get("foot_y", 481)))),
        frames_dir=str(sprite.get("frames_dir") or "frames"),
        lines=merged_lines,
        flight_enabled=bool(raw.get("flight_enabled", True)),
        root_dir=manifest_path.parent,
    )


def discover_characters(search_dirs: List[Path]) -> List[CharacterManifest]:
    found: List[CharacterManifest] = []
    seen: set[Path] = set()
    for base in search_dirs:
        if not base.is_dir():
            continue
        for manifest in sorted(base.glob("*/character.json")):
            real = manifest.resolve()
            if real in seen:
                continue
            seen.add(real)
            try:
                found.append(load_character(real))
            except Exception:
                continue
    return found
