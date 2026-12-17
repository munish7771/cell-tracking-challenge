"""Command line helpers for the initial CTC experiment scaffold."""

from __future__ import annotations

import argparse
import urllib.request
import zipfile
from pathlib import Path

import yaml


DATASET_URLS = {
    "DIC-C2DH-HeLa": "https://data.celltrackingchallenge.net/training-datasets/DIC-C2DH-HeLa.zip",
}


def download(dataset: str, data_dir: Path) -> None:
    if dataset not in DATASET_URLS:
        raise ValueError(f"Unsupported dataset: {dataset}")
    data_dir.mkdir(parents=True, exist_ok=True)
    archive = data_dir / f"{dataset}.zip"
    urllib.request.urlretrieve(DATASET_URLS[dataset], archive)
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(data_dir)
    print(f"Downloaded and extracted {dataset} under {data_dir}")


def run_baseline(config_path: Path, sequence: str | None) -> None:
    config = yaml.safe_load(config_path.read_text())
    dataset_root = Path(config["dataset_root"])
    sequence = sequence or config["sequence"]
    gt_dir = dataset_root / f"{sequence}_GT" / "SEG"
    files = sorted(gt_dir.glob("man_seg*.tif"))
    if not files:
        raise FileNotFoundError(f"No CTC reference segmentation TIFFs found in {gt_dir}")

    import numpy as np
    import tifffile
    from ultrack import MainConfig, Tracker

    labels = np.stack([tifffile.imread(path) for path in files])
    ultrack_config = MainConfig()
    tracker = Tracker(config=ultrack_config)
    tracker.track(labels=labels)
    output = Path(config["output_root"]) / config["dataset"] / sequence
    output.mkdir(parents=True, exist_ok=True)
    tracks = tracker.to_tracks_layer()[0]
    tracks.to_csv(output / "tracks.csv", index=False)
    print(f"Wrote tracks to {output}")
    print("Note: configure an isolated ultrack working database per run before parallel trials.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="ctc")
    subparsers = parser.add_subparsers(dest="command", required=True)
    download_parser = subparsers.add_parser("download", help="Download the configured CTC training dataset")
    download_parser.add_argument("--dataset", default="DIC-C2DH-HeLa", choices=DATASET_URLS)
    download_parser.add_argument("--data-dir", type=Path, default=Path("data"))
    run_parser = subparsers.add_parser("run", help="Run the ultrack reference-label baseline")
    run_parser.add_argument("--config", type=Path, default=Path("configs/baseline.yaml"))
    run_parser.add_argument("--sequence", choices=["01", "02"])
    args = parser.parse_args()
    if args.command == "download":
        download(args.dataset, args.data_dir)
    elif args.command == "run":
        run_baseline(args.config, args.sequence)


if __name__ == "__main__":
    main()
