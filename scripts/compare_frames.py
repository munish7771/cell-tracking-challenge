"""Create auditable side-by-side CTC image, ground-truth, and prediction comparisons."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageDraw


def grayscale(image: np.ndarray) -> Image.Image:
    image = np.asarray(image, dtype=np.float32)
    low, high = np.percentile(image, (1, 99))
    if high <= low:
        high = low + 1
    return Image.fromarray((np.clip((image - low) / (high - low), 0, 1) * 255).astype(np.uint8)).convert("RGB")


def colorize(labels: np.ndarray) -> Image.Image:
    labels = np.asarray(labels)
    rgb = np.zeros((*labels.shape, 3), dtype=np.uint8)
    ids = np.unique(labels)
    ids = ids[ids != 0]
    for label in ids:
        # Stable vivid color derived from the integer object/track ID.
        value = (int(label) * 2654435761) & 0xFFFFFFFF
        rgb[labels == label] = (70 + value % 186, 70 + (value >> 8) % 186, 70 + (value >> 16) % 186)
    return Image.fromarray(rgb)


def label_overlay(raw: np.ndarray, labels: np.ndarray, image_opacity: float = 0.22) -> Image.Image:
    """Show vivid categorical labels over a faint grayscale microscopy background."""
    background = np.asarray(grayscale(raw), dtype=np.float32)
    colors = np.asarray(colorize(labels), dtype=np.float32)
    combined = image_opacity * background + (1.0 - image_opacity) * colors
    return Image.fromarray(np.clip(combined, 0, 255).astype(np.uint8))


def boundary(labels: np.ndarray) -> np.ndarray:
    edge = np.zeros(labels.shape, dtype=bool)
    edge[1:] |= labels[1:] != labels[:-1]
    edge[:-1] |= labels[:-1] != labels[1:]
    edge[:, 1:] |= labels[:, 1:] != labels[:, :-1]
    edge[:, :-1] |= labels[:, :-1] != labels[:, 1:]
    return edge & (labels > 0)


def overlay(image: np.ndarray, labels: np.ndarray, color: tuple[int, int, int]) -> Image.Image:
    rgb = np.asarray(grayscale(image)).copy()
    mask = boundary(labels)
    rgb[mask] = color
    return Image.fromarray(rgb)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True, help="Root containing 01/, 01_GT/TRA/")
    parser.add_argument("--sequence", choices=["01", "02"], default="01")
    parser.add_argument("--run-dir", type=Path, required=True, help="Ultrack run directory containing ctc_export/")
    parser.add_argument("--frames", nargs="+", type=int, default=[0], help="Zero-based frame indices")
    parser.add_argument("--output-root", type=Path, default=Path("results/comparison"))
    parser.add_argument("--name", help="Comparison folder name; defaults to a timestamp")
    args = parser.parse_args()

    dataset_root = args.dataset_root
    image_files = sorted((dataset_root / args.sequence).glob("*.tif"))
    gt_files = sorted((dataset_root / f"{args.sequence}_GT" / "TRA").glob("man_track[0-9]*.tif"))
    pred_dir = args.run_dir / "ctc_export"
    pred_files = sorted(pred_dir.glob("mask*.tif"))
    if not image_files or not gt_files or not pred_files:
        raise FileNotFoundError(f"Need raw images, GT TRA masks, and predictions under {pred_dir}")
    if not (len(image_files) == len(gt_files) == len(pred_files)):
        raise ValueError(f"Frame counts differ: images={len(image_files)}, GT={len(gt_files)}, predictions={len(pred_files)}")

    name = args.name or f"{args.sequence}-{args.run_dir.name}-{datetime.now():%Y%m%d-%H%M%S}"
    root = args.output_root / name
    panels = {key: root / key for key in ("raw", "ground_truth", "prediction", "side_by_side")}
    for folder in panels.values():
        folder.mkdir(parents=True, exist_ok=True)

    manifest = {
        "sequence": args.sequence,
        "run_dir": str(args.run_dir.resolve()),
        "run_mode": "read from run.json if present",
        "explanation": {
            "raw": "Original grayscale microscopy frame.",
            "ground_truth": "Colorized CTC TRA labels over a faint raw-image background.",
            "prediction": "Colorized Ultrack CTC labels over a faint raw-image background.",
            "side_by_side": "Raw image, GT labels over raw, and Ultrack labels over raw.",
        },
        "frames": [],
    }
    run_json = args.run_dir / "run.json"
    if run_json.exists():
        metadata = json.loads(run_json.read_text())
        manifest["run_mode"] = metadata.get("experiment", "unknown")
        manifest["run_interpretation"] = metadata.get("interpretation", "")

    for index in args.frames:
        if index < 0 or index >= len(image_files):
            raise IndexError(f"Frame index {index} outside valid range 0..{len(image_files)-1}")
        raw = tifffile.imread(image_files[index])
        gt = tifffile.imread(gt_files[index])
        pred = tifffile.imread(pred_files[index])
        if raw.shape != gt.shape or raw.shape != pred.shape:
            raise ValueError(f"Frame {index} shape mismatch: {raw.shape}, {gt.shape}, {pred.shape}")
        stem = f"frame-{index:03d}"
        raw_img = grayscale(raw)
        gt_img, pred_img = label_overlay(raw, gt), label_overlay(raw, pred)
        raw_img.save(panels["raw"] / f"{stem}.png")
        gt_img.save(panels["ground_truth"] / f"{stem}.png")
        pred_img.save(panels["prediction"] / f"{stem}.png")
        w, h = gt_img.size
        sheet = Image.new("RGB", (3 * w, h + 32), "white")
        draw = ImageDraw.Draw(sheet)
        for i, (img, title) in enumerate(((raw_img, "Raw microscopy image"), (gt_img, "GT TRA labels (colorized)"), (pred_img, "Ultrack labels (colorized)"))):
            x = i * w
            sheet.paste(img, (x, 32))
            draw.text((x + 8, 8), title, fill="black")
        sheet.save(panels["side_by_side"] / f"{stem}.png")
        manifest["frames"].append({"index": index, "raw": image_files[index].name, "gt": gt_files[index].name, "prediction": pred_files[index].name})

    (root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (root / "README.md").write_text(
        "# Frame comparison\n\n"
        "Open `side_by_side/` for composites showing the raw microscopy frame, colorized ground-truth labels, "
        "and colorized prediction labels. Individual panels are in `raw/`, `ground_truth/`, and `prediction/`. "
        "Ground-truth TRA TIFFs store integer labels, so a grayscale viewer can make them look black. "
        "See `manifest.json` for paths and run mode.\n"
    )
    print(f"Comparison saved under {root}")


if __name__ == "__main__":
    main()
