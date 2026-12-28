"""CLI entrypoint: `python3 -m chibi_pet {run,pack,forge,list,doctor}`."""

from __future__ import annotations

import argparse
from pathlib import Path

from .doctor import run_doctor
from .forge import DEFAULT_IMAGE_MODEL, DEFAULT_TEXT_MODEL, forge_character
from .schema import POSE_PRESETS, discover_characters

REPO_ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser(
        prog="chibi-forge",
        description="ChibiPet Forge — create and run a desktop companion from character art.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Launch a character pack on your desktop.")
    p_run.add_argument("character", nargs="?", default=str(REPO_ROOT / "examples" / "pixel_fox"), help="Path to character directory or character.json")

    p_pack = sub.add_parser("pack", help="Prepare an agent-authored character and local pose images offline.")
    p_pack.add_argument("character", type=Path, help="Folder containing character.json and raw/<pose>.png.")
    p_pack.add_argument("--preset", choices=list(POSE_PRESETS), default="mini")
    p_pack.add_argument("--run", action="store_true", help="Launch the prepared pet.")

    p_forge = sub.add_parser("forge", help="Generate a character pack from 1 reference image using Gemini.")
    p_forge.add_argument("reference", help="Path to your character reference image (PNG/JPEG/WebP).")
    p_forge.add_argument("--id", required=True, help="Short slug id (e.g. kitsu, cyber_cat).")
    p_forge.add_argument("--name", default="", help="Display name (defaults to title-cased id).")
    p_forge.add_argument("--out", default="characters", help="Output root directory (default: characters/).")
    p_forge.add_argument("--preset", choices=list(POSE_PRESETS.keys()), default="standard", help="Pose preset: mini (4), standard (17), full (24).")
    p_forge.add_argument("--poses", default="", help="Comma-separated custom pose list overriding --preset.")
    p_forge.add_argument("--image-model", default=DEFAULT_IMAGE_MODEL, help=f"Gemini image model (default: {DEFAULT_IMAGE_MODEL}).")
    p_forge.add_argument("--text-model", default=DEFAULT_TEXT_MODEL, help=f"Gemini text/multimodal model for persona (default: {DEFAULT_TEXT_MODEL}).")
    p_forge.add_argument("--lang", default="zh", choices=["zh", "en"], help="Language for generated persona/lines.")
    p_forge.add_argument("--style", default="", help="Optional extra art style hint.")
    p_forge.add_argument("--foot-y", type=int, default=481, help="Foot baseline Y on 512x512 canvas (default: 481).")
    p_forge.add_argument("--delay", type=float, default=0.8, help="Seconds to pause between Gemini image calls.")
    p_forge.add_argument("--skip-persona", action="store_true", help="Skip Gemini persona drafting and use defaults.")
    p_forge.add_argument("--dry-run", action="store_true", help="Preview prompts & paths without calling Gemini.")

    sub.add_parser("list", help="List character packs in ./characters and ./examples.")
    sub.add_parser("doctor", help="Check Python, PyQt5, screen capture backend, and Gemini SDK.")

    args = ap.parse_args()
    if args.cmd == "doctor":
        return run_doctor()
    if args.cmd == "list":
        chars = discover_characters([Path.cwd() / "characters", Path.cwd() / "examples", REPO_ROOT / "characters", REPO_ROOT / "examples"])
        if not chars:
            print("No character packs found.")
            return 0
        for c in chars:
            pngs = len(list(c.frames_path.glob("*.png"))) if c.frames_path.is_dir() else 0
            print(f"- {c.id:<16} {c.display_name:<20} ({pngs} sprites)  {c.root_dir}")
        return 0
    if args.cmd == "forge":
        forge_character(
            reference_image=Path(args.reference),
            out_dir=Path(args.out),
            char_id=args.id,
            display_name=args.name,
            preset=args.preset,
            custom_poses=args.poses,
            image_model=args.image_model,
            text_model=args.text_model,
            language=args.lang,
            style_hint=args.style,
            foot_y=args.foot_y,
            delay_s=args.delay,
            skip_persona=args.skip_persona,
            dry_run=args.dry_run,
        )
        return 0
    if args.cmd == "pack":
        from .sprites import pack_character

        result = pack_character(args.character, args.preset)
        print(f"{result.display_name} · {len(POSE_PRESETS[args.preset])} poses · {result.root_dir / 'qa_sheet.png'}", flush=True)
        if not args.run:
            return 0

    if args.cmd in ("run", "pack"):
        from .runtime import run_character

        return run_character(args.character)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
