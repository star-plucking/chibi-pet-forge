"""Gemini-powered character pack generator (`chibi-forge`).

Uploads a single character reference image and uses:
- `gemini-helium` (Interactions API) to draft character.json (persona, speech_style, lore, lines)
- `gemini-nano-banana-3` (Interactions API on v1beta, native alpha PNG) or
  `gemini-nano-banana-2.1` (solid white bg + automatic floodfill cutout & defringe)
  to generate consistent 512x512 RGBA sprite frames + a dark/teal QA contact sheet.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schema import DEFAULT_LINES, POSE_PRESETS, STANDARD_POSES, CharacterManifest, slugify_id

DEFAULT_IMAGE_MODEL = "gemini-nano-banana-3"
DEFAULT_TEXT_MODEL = "gemini-helium"


def _guess_mime(path: Path) -> str:
    mt, _ = mimetypes.guess_type(str(path))
    if mt in ("image/png", "image/jpeg", "image/webp"):
        return mt
    return "image/png"


def _read_image_b64(path: Path) -> tuple[str, str]:
    return base64.b64encode(path.read_bytes()).decode("ascii"), _guess_mime(path)


def _extract_json_obj(raw_text: str) -> Dict[str, Any]:
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text or "", flags=re.S).strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.I | re.S).strip()
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    m = re.search(r"\{.*\}", cleaned, flags=re.S)
    if m:
        obj = json.loads(m.group(0))
        if isinstance(obj, dict):
            return obj
    raise ValueError(f"Model did not return valid JSON: {raw_text[:200]}")


def resolve_poses(preset: str, custom_poses: str = "") -> List[str]:
    if custom_poses.strip():
        poses = [p.strip() for p in custom_poses.split(",") if p.strip()]
        invalid = [p for p in poses if p not in STANDARD_POSES]
        if invalid:
            raise ValueError(f"Unknown pose(s): {', '.join(invalid)}. Valid: {', '.join(STANDARD_POSES)}")
        return poses
    if preset not in POSE_PRESETS:
        raise ValueError(f"Unknown preset '{preset}'. Choose from: {', '.join(POSE_PRESETS)}")
    return list(POSE_PRESETS[preset])


def build_sprite_prompt(
    pose_name: str,
    visual_description: str,
    style_hint: str = "",
    transparent_native: bool = True,
) -> str:
    spec = STANDARD_POSES[pose_name]
    bg_block = (
        "Output ONLY the isolated full-body character on a pure transparent background with NO floor shadow, NO text, NO borders, and generous empty margin on all sides."
        if transparent_native
        else "Output ONLY the isolated full-body character on a pure flat solid #FFFFFF white background with NO floor shadow, NO text, NO borders, NO floating sparkles/icons, and generous white margin on all sides."
    )
    parts = [
        "Generate a single 1:1 chibi desktop-pet sprite matching the EXACT character design, outfit, face, hair, colors, line weight, and soft cel-shading of the reference image.",
        f"Pose (`{pose_name}`): {spec['prompt']}",
    ]
    if visual_description.strip():
        parts.append(f"Character visual anchors to preserve 100%: {visual_description.strip()}")
    if style_hint.strip():
        parts.append(f"Extra style hint: {style_hint.strip()}")
    parts.append("Proportions: cute ~2.2-head-tall chibi full body with clean closed outer lineart.")
    parts.append(bg_block)
    return "\n".join(parts)


def draft_character_manifest(
    client: Any,
    ref_path: Path,
    char_id: str,
    display_name: str,
    language: str = "zh",
    text_model: str = DEFAULT_TEXT_MODEL,
) -> CharacterManifest:
    b64, mime = _read_image_b64(ref_path)
    lang_note = "Simplified Chinese" if language.lower().startswith("zh") else "English"
    prompt = (
        f"Analyze the attached character reference image and design a charming desktop-pet profile in {lang_note}.\n"
        f"Suggested id: {char_id!r}, display_name: {display_name!r}.\n"
        "Return ONLY one valid JSON object (no markdown fences) with keys:\n"
        "- display_name: string\n"
        "- tagline: short 1-line intro\n"
        "- visual_description: detailed English description of hair, eyes, ears, outfit, colors, accessories (used to lock consistency across generated sprites!)\n"
        "- personality: concise persona paragraph for AI banter\n"
        "- speech_style: concise voice/tone rules\n"
        "- lore: array of 3-4 short backstory bullet strings\n"
        "- theme: {\"accent_color\":\"#hex\",\"bubble_bg\":\"#hex\",\"bubble_border\":\"#hex\",\"bubble_text\":\"#hex\"}\n"
        "- lines: object with 2-3 short cute lines for each key in "
        "[startup, greet, pat, sleep, wake, eat, tea, cheer, watch, typing, facepalm, shock, pout, cry, dizzy, peek, idle_chat]."
    )
    interaction = client.interactions.create(
        model=text_model,
        input=[
            {"type": "text", "text": prompt},
            {"type": "image", "data": b64, "mime_type": mime},
        ],
    )
    data = _extract_json_obj(interaction.output_text or "")
    theme = data.get("theme") if isinstance(data.get("theme"), dict) else {}
    lines = dict(DEFAULT_LINES)
    if isinstance(data.get("lines"), dict):
        for k, v in data["lines"].items():
            if isinstance(v, list) and v:
                lines[str(k)] = [str(x) for x in v if str(x).strip()]
    return CharacterManifest(
        id=slugify_id(char_id),
        display_name=str(data.get("display_name") or display_name),
        tagline=str(data.get("tagline") or ""),
        visual_description=str(data.get("visual_description") or ""),
        personality=str(data.get("personality") or ""),
        speech_style=str(data.get("speech_style") or ""),
        lore=[str(x) for x in (data.get("lore") or []) if str(x).strip()],
        accent_color=str(theme.get("accent_color") or "#6C8CFF"),
        bubble_bg=str(theme.get("bubble_bg") or "#FFF9F5"),
        bubble_border=str(theme.get("bubble_border") or "#3F3554"),
        bubble_text=str(theme.get("bubble_text") or "#2C233B"),
        lines=lines,
    )


def generate_single_sprite(
    client: Any,
    ref_path: Path,
    pose_name: str,
    raw_out: Path,
    visual_description: str = "",
    style_hint: str = "",
    image_model: str = DEFAULT_IMAGE_MODEL,
    image_size: str = "1K",
    thinking_level: str = "medium",
) -> Path:
    b64, mime = _read_image_b64(ref_path)
    is_nb3 = image_model == "gemini-nano-banana-3"
    prompt = build_sprite_prompt(
        pose_name=pose_name,
        visual_description=visual_description,
        style_hint=style_hint,
        transparent_native=is_nb3,
    )
    kwargs: Dict[str, Any] = {
        "model": image_model,
        "input": [
            {"type": "text", "text": prompt},
            {"type": "image", "data": b64, "mime_type": mime},
        ],
        "response_modalities": ["image"],
    }
    if is_nb3:
        kwargs["generation_config"] = {"thinking_level": thinking_level}
        kwargs["response_format"] = {
            "type": "image",
            "background": "transparent",
            "mime_type": "image/png",
            "aspect_ratio": "1:1",
            "image_size": image_size,
        }
    interaction = client.interactions.create(**kwargs)
    img_out = interaction.output_image
    if img_out is None or not getattr(img_out, "data", None):
        raise RuntimeError(f"Gemini returned no image for pose '{pose_name}'.")
    raw_out.parent.mkdir(parents=True, exist_ok=True)
    raw_out.write_bytes(base64.b64decode(img_out.data))
    return raw_out


def forge_character(
    reference_image: Path,
    out_dir: Path,
    char_id: str,
    display_name: str = "",
    preset: str = "standard",
    custom_poses: str = "",
    image_model: str = DEFAULT_IMAGE_MODEL,
    text_model: str = DEFAULT_TEXT_MODEL,
    language: str = "zh",
    style_hint: str = "",
    foot_y: int = 481,
    delay_s: float = 0.8,
    skip_persona: bool = False,
    dry_run: bool = False,
) -> Path:
    ref = reference_image.expanduser().resolve()
    if not ref.exists():
        raise FileNotFoundError(f"Reference image not found: {ref}")

    cid = slugify_id(char_id or ref.stem)
    name = display_name.strip() or cid.replace("_", " ").title()
    poses = resolve_poses(preset, custom_poses)
    pack_dir = out_dir.expanduser().resolve() / cid
    raw_dir = pack_dir / "raw"
    frames_dir = pack_dir / "frames"

    if dry_run:
        print(f"[DRY RUN] Character pack: {pack_dir}")
        print(f"  Reference : {ref}")
        print(f"  Models    : persona={text_model} | sprites={image_model}")
        print(f"  Poses ({len(poses)}): {', '.join(poses)}")
        for p in poses[:3]:
            print(f"\n--- Sample prompt ({p}) ---\n{build_sprite_prompt(p, '', style_hint, image_model == 'gemini-nano-banana-3')}")
        if len(poses) > 3:
            print(f"\n... ({len(poses) - 3} more poses omitted in dry-run preview)")
        return pack_dir

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY environment variable is not set. "
            "Export your key locally (`export GEMINI_API_KEY=...`) or pass --dry-run to preview."
        )

    from google import genai
    from .sprites import build_qa_sheet, process_sprite_file

    client = genai.Client(http_options={"api_version": "v1beta", "timeout": 300_000})

    if skip_persona:
        manifest = CharacterManifest(id=cid, display_name=name, foot_y=foot_y, root_dir=pack_dir)
    else:
        print(f"[1/3] Drafting character profile & lore with {text_model} ...")
        manifest = draft_character_manifest(
            client=client,
            ref_path=ref,
            char_id=cid,
            display_name=name,
            language=language,
            text_model=text_model,
        )
        manifest.foot_y = foot_y
        manifest.root_dir = pack_dir

    manifest_path = manifest.save(pack_dir / "character.json")
    print(f"      Saved {manifest_path}")

    print(f"[2/3] Generating {len(poses)} sprite(s) with {image_model} ...")
    qa_items = []
    for idx, pose in enumerate(poses, start=1):
        raw_out = raw_dir / f"{cid}_{pose}.png"
        frame_out = frames_dir / f"{pose}.png"
        print(f"      ({idx}/{len(poses)}) {pose} ...", flush=True)
        generate_single_sprite(
            client=client,
            ref_path=ref,
            pose_name=pose,
            raw_out=raw_out,
            visual_description=manifest.visual_description,
            style_hint=style_hint,
            image_model=image_model,
        )
        bbox = process_sprite_file(
            raw_path=raw_out,
            out_path=frame_out,
            target_height=int(STANDARD_POSES[pose]["height"]),
            foot_y=foot_y,
            peek_right=(pose == "peek_edge"),
        )
        qa_items.append((pose, frame_out))
        print(f"           normalized bbox={bbox}")
        if idx < len(poses) and delay_s > 0:
            time.sleep(delay_s)

    print("[3/3] Rendering QA contact sheet ...")
    qa_path = build_qa_sheet(qa_items, pack_dir / "qa_sheet.png", foot_y=foot_y)
    if qa_path:
        print(f"      Saved {qa_path}")
    print(f"\nDone! Launch your new pet with:\n  python3 -m chibi_pet run {pack_dir}")
    return pack_dir
