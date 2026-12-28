"""Sprite background cleanup, anti-aliased defringing, 512x512 normalization, and QA sheets."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from PIL import Image, ImageDraw

from .schema import POSE_PRESETS, STANDARD_POSES, CharacterManifest, load_character


def remove_white_bg_floodfill(
    im: Image.Image,
    white_thresh: int = 238,
    sat_thresh: int = 26,
    soft_band: int = 2,
) -> Image.Image:
    """Remove exterior white background connected to borders while preserving white outfits/eyes."""
    import numpy as np
    from scipy import ndimage

    rgba = np.array(im.convert("RGBA"))
    rgb = rgba[:, :, :3].astype(np.int16)
    alpha_in = rgba[:, :, 3]
    if (alpha_in < 20).mean() > 0.08:
        # Already has real alpha transparency (e.g. Nano Banana 3 background="transparent").
        alpha = np.where(alpha_in < 16, 0, alpha_in).astype(np.uint8)
        out = rgba.copy()
        out[:, :, 3] = alpha
        return Image.fromarray(out, "RGBA")

    maxc = rgb.max(axis=2)
    minc = rgb.min(axis=2)
    sat = maxc - minc
    is_bg_candidate = ((minc >= white_thresh) & (sat <= sat_thresh)) | (alpha_in < 16)

    labeled, _ = ndimage.label(is_bg_candidate)
    border_labels = set()
    border_labels.update(np.unique(labeled[0, :]).tolist())
    border_labels.update(np.unique(labeled[-1, :]).tolist())
    border_labels.update(np.unique(labeled[:, 0]).tolist())
    border_labels.update(np.unique(labeled[:, -1]).tolist())
    border_labels.discard(0)
    bg_mask = np.isin(labeled, list(border_labels))

    out = rgba.copy()
    alpha = np.where(bg_mask, 0, np.minimum(255, alpha_in)).astype(np.float32)

    if soft_band > 0:
        near_bg = ndimage.binary_dilation(bg_mask, iterations=soft_band) & (~bg_mask)
        lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
        fringe = near_bg & (lum > 185) & (sat < 55)
        fringe_alpha = np.clip((252.0 - lum) / (252.0 - 180.0) * 255.0, 0.0, 255.0)
        alpha = np.where(fringe, np.minimum(alpha, fringe_alpha), alpha)

        semi = (alpha > 8) & (alpha < 250) & near_bg
        a_norm = np.clip(alpha / 255.0, 0.08, 1.0)[:, :, None]
        rgb_f = rgba[:, :, :3].astype(np.float32)
        unmixed = np.clip((rgb_f - 255.0 * (1.0 - a_norm)) / a_norm, 0.0, 255.0)
        out[:, :, :3] = np.where(semi[:, :, None], unmixed.astype(np.uint8), out[:, :, :3])

    # Drop stray disconnected dust specks
    fg_lbl, n_comp = ndimage.label(alpha > 24, structure=np.ones((3, 3)))
    if n_comp > 1:
        sizes = ndimage.sum(alpha > 24, fg_lbl, index=np.arange(1, n_comp + 1))
        keep_ids = [i + 1 for i, sz in enumerate(sizes) if sz >= 120]
        if keep_ids:
            alpha = np.where(np.isin(fg_lbl, keep_ids), alpha, 0.0)

    out[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def normalize_sprite(
    src: Image.Image,
    out_size: int = 512,
    target_height: int = 428,
    foot_y: int = 481,
    peek_right: bool = False,
) -> Image.Image:
    """Crop transparent margins and align sprite on a uniform RGBA canvas grounded at foot_y."""
    im = src.convert("RGBA")
    bbox = im.split()[-1].point(lambda a: 255 if a > 28 else 0).getbbox()
    if bbox is None:
        raise ValueError("Sprite is completely transparent after background cleanup.")
    cropped = im.crop(bbox)
    cw, ch = cropped.size
    max_w = int(out_size * (0.72 if peek_right else 0.94))
    scale = min(target_height / max(1, ch), max_w / max(1, cw))
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (out_size, out_size), (0, 0, 0, 0))
    if peek_right:
        paste_x = out_size - nw
        paste_y = max(16, min(out_size - nh - 12, (out_size - nh) // 2 + 12))
    else:
        paste_x = (out_size - nw) // 2
        paste_y = max(8, foot_y - nh)
    canvas.paste(resized, (paste_x, paste_y), resized)
    return canvas


def process_sprite_file(
    raw_path: Path,
    out_path: Path,
    target_height: int = 428,
    foot_y: int = 481,
    white_thresh: int = 238,
    peek_right: bool = False,
) -> Tuple[int, int, int, int]:
    cleaned = remove_white_bg_floodfill(Image.open(raw_path), white_thresh=white_thresh)
    norm = normalize_sprite(cleaned, target_height=target_height, foot_y=foot_y, peek_right=peek_right)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    norm.save(out_path, "PNG")
    bbox = norm.getbbox() or (0, 0, 0, 0)
    return bbox


def build_qa_sheet(
    items: Iterable[Tuple[str, Path]],
    out_path: Path,
    foot_y: int = 481,
    cols: int = 4,
    cell: int = 240,
) -> Optional[Path]:
    entries: List[Tuple[str, Path]] = [(label, p) for label, p in items if p.exists()]
    if not entries:
        return None
    rows = (len(entries) + cols - 1) // cols
    pad = 16
    sheet = Image.new("RGBA", (cols * cell + pad, rows * (cell + 26) + pad), (24, 28, 38, 255))
    draw = ImageDraw.Draw(sheet)
    for idx, (label, path) in enumerate(entries):
        r, c = divmod(idx, cols)
        x0 = pad // 2 + c * cell + 6
        y0 = pad // 2 + r * (cell + 26) + 6
        sz = cell - 12
        bg_col = (28, 33, 46, 255) if (r + c) % 2 == 0 else (68, 108, 98, 255)
        draw.rectangle([x0, y0, x0 + sz, y0 + sz], fill=bg_col, outline=(120, 130, 150, 255))
        gy = y0 + int(round(sz * (foot_y / 512.0)))
        draw.line([x0, gy, x0 + sz, gy], fill=(255, 196, 92, 180), width=1)
        im = Image.open(path).convert("RGBA").resize((sz, sz), Image.Resampling.LANCZOS)
        sheet.alpha_composite(im, (x0, y0))
        draw.text((x0 + 6, y0 + sz + 4), label, fill=(235, 240, 248, 255))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out_path, "PNG")
    return out_path


def pack_character(folder: Path, preset: str = "mini") -> CharacterManifest:
    """Normalize local artwork into a new character pack without calling an API."""
    pet = load_character(folder)
    root = pet.root_dir
    if pet.id != root.name or pet.id == "template" or not pet.display_name.strip():
        raise ValueError("Use a named character and match its id to the folder name.")
    if pet.frames_dir != "frames":
        raise ValueError("Set sprite.frames_dir to 'frames' for a local pack.")

    poses = POSE_PRESETS[preset]
    sources = {name: root / "raw" / f"{name}.png" for name in poses}
    missing = [path.name for path in sources.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing in {root / 'raw'}: {', '.join(missing)}")

    items = []
    for name, source in sources.items():
        dest = pet.frames_path / source.name
        process_sprite_file(
            source, dest, target_height=STANDARD_POSES[name]["height"],
            foot_y=pet.foot_y, peek_right=name == "peek_edge",
        )
        items.append((name, dest))
    build_qa_sheet(items, root / "qa_sheet.png", foot_y=pet.foot_y)
    return pet
