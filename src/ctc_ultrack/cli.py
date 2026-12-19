"""Command line helpers for reproducible CTC/Ultrack experiments."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


DATASET_URLS = {
    "DIC-C2DH-HeLa": "https://data.celltrackingchallenge.net/training-datasets/DIC-C2DH-HeLa.zip",
}
EVALUATORS = ("DET", "SEG", "TRA")


def download(dataset: str, data_dir: Path) -> None:
    if dataset not in DATASET_URLS:
        raise ValueError(f"Unsupported dataset: {dataset}")
    data_dir.mkdir(parents=True, exist_ok=True)
    archive = data_dir / f"{dataset}.zip"
    urllib.request.urlretrieve(DATASET_URLS[dataset], archive)
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(data_dir)
    print(f"Downloaded and extracted {dataset} under {data_dir}")


def _git_revision() -> str | None:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _version(package: str) -> str | None:
    try:
        from importlib.metadata import version

        return version(package)
    except Exception:
        return None


def _serialize_config(config: Any) -> dict[str, Any]:
    """Serialize Pydantic v1/v2 configuration objects."""
    if hasattr(config, "model_dump"):
        return config.model_dump(mode="json")
    if hasattr(config, "dict"):
        return config.dict()
    raise TypeError(f"Unsupported Ultrack config object: {type(config).__name__}")


def _resolve_evaluator(name: str, configured: dict[str, str]) -> str | None:
    candidate = configured.get(name) or shutil.which(name)
    if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
        return str(Path(candidate).resolve())
    return None


def sync_results(source: str, destination: Path) -> None:
    """Pull result directories from a remote host into persistent local storage."""
    destination.mkdir(parents=True, exist_ok=True)
    command = ["rsync", "-av", "--partial", source.rstrip("/") + "/", str(destination) + "/"]
    subprocess.run(command, check=True)


def _run_evaluator(
    gt_dir: Path, result_dir: Path, log_path: Path, num_threads: int = 1
) -> dict[str, Any]:
    executable = shutil.which("ctc_evaluate")
    if executable is None:
        return {"available": False, "reason": "ctc_evaluate not found on PATH"}
    command = [
        executable, "--gt", str(gt_dir), "--res", str(result_dir),
        "--det", "--seg", "--tra", "--num-threads", str(num_threads),
    ]
    started = time.perf_counter()
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    elapsed = time.perf_counter() - started
    log_path.write_text(
        f"$ {' '.join(command)}\nexit_code={result.returncode}\n\n"
        f"--- stdout ---\n{result.stdout}\n--- stderr ---\n{result.stderr}"
    )
    scores = {}
    for metric in EVALUATORS:
        for line in result.stdout.splitlines():
            if line.strip().startswith(f"{metric}:"):
                try:
                    scores[metric] = float(line.split(":", 1)[1].strip())
                except ValueError:
                    pass
    return {
        "available": True,
        "command": command,
        "exit_code": result.returncode,
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
        "scores": scores,
        "runtime_seconds": elapsed,
        "log": str(log_path),
    }


def run_baseline(
    config_path: Path, sequence: str | None, run_name: str | None = None,
    evaluate: bool = True, mode: str = "raw",
) -> Path:
    config = yaml.safe_load(config_path.read_text()) or {}
    dataset_root = Path(config["dataset_root"]).expanduser()
    dataset = config["dataset"]
    sequence = sequence or config.get("sequence", "01")
    gt_dir = dataset_root / f"{sequence}_GT"
    image_frames = sorted((dataset_root / sequence).glob("*.tif"))
    if not image_frames:
        raise FileNotFoundError(f"No raw TIFF frames found in {dataset_root / sequence}")

    import numpy as np
    import tifffile
    import ultrack
    from ultrack import MainConfig, Tracker, to_ctc

    if mode == "oracle":
        mask_files = sorted((gt_dir / "TRA").glob("man_track[0-9]*.tif"))
        if len(mask_files) != len(image_frames):
            raise ValueError(f"Expected one TRA mask per image ({len(image_frames)}), found {len(mask_files)}")
        input_data = np.stack([tifffile.imread(path) for path in mask_files])
        if not np.issubdtype(input_data.dtype, np.integer):
            raise ValueError(f"Expected integer reference masks, got {input_data.dtype}")
    else:
        from ultrack.imgproc import detect_foreground, robust_invert

        images = np.stack([tifffile.imread(path) for path in image_frames])
        input_data = images

    run_name = run_name or datetime.now().strftime("%Y%m%d-%H%M%S")
    output_root = Path(config.get("output_root", "results"))
    run_dir = output_root / dataset / sequence / run_name
    if run_dir.exists():
        raise FileExistsError(f"Run directory already exists: {run_dir}; choose another --run-name")
    run_dir.mkdir(parents=True)

    started = time.perf_counter()
    ultrack_config = MainConfig()
    ultrack_config.data_config.working_dir = str((run_dir / "ultrack").resolve())
    for section, values in config.get("ultrack", {}).items():
        if section == "config":
            continue
        target = getattr(ultrack_config, section)
        for key, value in (values or {}).items():
            setattr(target, key, value)

    tracker = Tracker(config=ultrack_config)
    if mode == "oracle":
        tracker.track(labels=input_data)
    else:
        preprocess = config.get("preprocessing", {})
        foreground = np.stack([
            detect_foreground(frame, **preprocess.get("detect_foreground", {}))
            for frame in images
        ])
        contours = np.stack([
            robust_invert(frame, **preprocess.get("robust_invert", {})) for frame in images
        ])
        np.savez_compressed(run_dir / "preprocessing_inputs.npz", foreground=foreground, contours=contours)
        tracker.track(foreground=foreground, contours=contours)
    tracks, _ = tracker.to_tracks_layer()
    tracks.to_csv(run_dir / "tracks.csv", index=False)
    export_dir = run_dir / "ctc_export"
    to_ctc(export_dir, ultrack_config, overwrite=True)
    tracking_seconds = time.perf_counter() - started

    # Evaluators expect dataset/<sequence>_RES/ directory names.
    result_sequence_dir = run_dir / "evaluator" / f"{sequence}_RES"
    result_sequence_dir.parent.mkdir()
    if result_sequence_dir.exists():
        raise FileExistsError(
            f"CTC evaluator output directory exists: {result_sequence_dir}. "
            "Move it aside before evaluation to avoid mixing runs."
        )
    shutil.copytree(export_dir, result_sequence_dir)
    try:
        if evaluate:
            evaluation = _run_evaluator(
                gt_dir, result_sequence_dir, run_dir / "ctc_evaluate.log",
                int(config.get("evaluation", {}).get("num_threads", 1)),
            )
        else:
            evaluation = {"available": False, "reason": "evaluation disabled"}
    finally:
        shutil.rmtree(result_sequence_dir, ignore_errors=True)

    report: dict[str, Any] = {
        "run_id": run_name,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "completed",
        "experiment": "reference_tracking_mask_linking_oracle" if mode == "oracle" else "raw_image_classical_preprocessing",
        "interpretation": (
            "Oracle CTC TRA masks were supplied as input; diagnostic only." if mode == "oracle"
            else "Raw images were processed with Ultrack detect_foreground and robust_invert defaults; this is a classical end-to-end baseline, not a learned segmentation model."
        ),
        "dataset": dataset,
        "sequence": sequence,
        "frames": len(image_frames),
        "frame_shape_yx": list(input_data.shape[1:]),
        "input_files_sha256": hashlib.sha256(
            "".join(hashlib.sha256(path.read_bytes()).hexdigest() for path in image_frames).encode()
        ).hexdigest(),
        "config_path": str(config_path.resolve()),
        "config": config,
        "resolved_ultrack_config": _serialize_config(ultrack_config),
        "software": {
            "python": sys.version,
            "platform": platform.platform(),
            "ultrack": getattr(ultrack, "__version__", _version("ultrack")),
            "numpy": _version("numpy"),
            "tifffile": _version("tifffile"),
            "git_revision": _git_revision(),
        },
        "runtime_seconds": {"tracking_and_export": tracking_seconds},
        "metrics": {
            name: {
                "available": evaluation.get("available", False),
                "score": evaluation.get("scores", {}).get(name),
                "exit_code": evaluation.get("exit_code"),
            }
            for name in EVALUATORS
        },
        "evaluation": evaluation,
        "outputs": {
            "ctc_export": str(export_dir.resolve()),
            "tracks_csv": str((run_dir / "tracks.csv").resolve()),
        },
        "diagnostic_guidance": _diagnostic_guidance(evaluation),
    }
    (run_dir / "run.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    (run_dir / "report.md").write_text(_markdown_report(report))
    print(f"Run complete: {run_dir}")
    print((run_dir / "report.md").read_text())
    return run_dir


def _diagnostic_guidance(metrics: dict[str, Any]) -> list[str]:
    notes = ["Use saved foreground/contour inputs and per-stage logs to localize any segmentation or tracking errors."]
    if not all(metrics.get(name, {}).get("available") for name in EVALUATORS):
        notes.append("Install py-ctcmetrics so ctc_evaluate is on PATH, then rerun evaluation.")
    elif any(metrics[name].get("exit_code") != 0 for name in EVALUATORS):
        notes.append("At least one CTC evaluator failed; inspect its saved log before interpreting any score.")
    else:
        notes.append("Compare DET/TRA errors against the reference-mask ceiling to choose the next linking diagnostic.")
    return notes


def _markdown_report(report: dict[str, Any]) -> str:
    metric_lines = []
    for name in EVALUATORS:
        result = report["metrics"].get(name, {})
        value = result.get("score")
        status = f"{value:.6f}" if value is not None else ("unavailable" if not result.get("available") else f"failed (exit {result.get('exit_code')})")
        metric_lines.append(f"| {name} | {status} |")
    guidance = "\n".join(f"- {item}" for item in report["diagnostic_guidance"])
    return (
        f"# Baseline run: {report['run_id']}\n\n"
        f"- Dataset/sequence: `{report['dataset']}/{report['sequence']}`\n"
        f"- Frames: {report['frames']} ({report['frame_shape_yx'][0]} × {report['frame_shape_yx'][1]})\n"
        f"- Runtime (tracking and export): {report['runtime_seconds']['tracking_and_export']:.2f} s\n"
        f"- Git revision: `{report['software']['git_revision'] or 'unknown'}`\n\n"
        f"Ultrack input: {report['interpretation']}\n\n"
        "## CTC metrics\n\n| Metric | Score/status |\n|---|---|\n" + "\n".join(metric_lines) + "\n\n"
        "## What to inspect next\n\n" + guidance + "\n\n"
        f"Full configuration and logs: `{report['outputs']['ctc_export'].rsplit('/', 1)[0]}`\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="ctc")
    subparsers = parser.add_subparsers(dest="command", required=True)
    download_parser = subparsers.add_parser("download", help="Download the configured CTC training dataset")
    download_parser.add_argument("--dataset", default="DIC-C2DH-HeLa", choices=DATASET_URLS)
    download_parser.add_argument("--data-dir", type=Path, default=Path("data"))
    sync_parser = subparsers.add_parser("sync", help="Pull cluster results to persistent local storage")
    sync_parser.add_argument("source", help="SSH rsync source, e.g. Emmy:/path/to/results/")
    sync_parser.add_argument("--destination", type=Path, default=Path("results-archive"))
    run_parser = subparsers.add_parser("run", help="Run raw-image or oracle-mask baseline")
    run_parser.add_argument("--config", type=Path, default=Path("configs/baseline.yaml"))
    run_parser.add_argument("--sequence", choices=["01", "02"])
    run_parser.add_argument("--run-name", help="Unique name for this run; defaults to current timestamp")
    run_parser.add_argument("--no-evaluate", action="store_true", help="Skip optional official CTC evaluators")
    run_parser.add_argument("--mode", choices=["raw", "oracle"], default="raw")
    args = parser.parse_args()
    if args.command == "download":
        download(args.dataset, args.data_dir)
    elif args.command == "sync":
        sync_results(args.source, args.destination)
    elif args.command == "run":
        run_baseline(args.config, args.sequence, args.run_name, evaluate=not args.no_evaluate, mode=args.mode)


if __name__ == "__main__":
    main()
