# Cell Tracking Challenge experiments

Reproducible experiments for evaluating [ultrack](https://github.com/royerlab/ultrack) on Cell Tracking Challenge (CTC) data, then searching for changes that improve held-out validation performance.

## First experiment

- **Dataset:** `DIC-C2DH-HeLa`, the smallest listed 2D real training download (37 MB).
- **Sequences:** `01` and `02` are kept separate. Start with `01`; reserve `02` for validation. Do not tune against the held-out sequence.
- **Quick local baseline:** use CTC reference segmentation labels as ultrack input. This measures linking/tracking conditional on reference segmentations; it is not the published Ultrack CTC submission and is not an end-to-end segmentation baseline.
- **Metrics:** report CTC `SEG` and `TRA` separately. For label-input experiments, segmentation is supplied by the reference labels, so interpret `SEG` accordingly. Record runtime and configuration with every result.

The official CTC page lists DIC-C2DH-HeLa training data at 37 MB and its test set at 41 MB. Download training data only for development. Follow the [CTC image use conditions](https://celltrackingchallenge.net/datasets/) and acknowledge the challenge and cite its paper in any resulting publication.

## Workflow

1. Install Python 3.10+ and create an environment: `python -m venv .venv && source .venv/bin/activate && pip install -e '.[dev]'`.
2. Download and unpack the training archive: `ctc download` (or `python -m ctc_ultrack.cli download`).
3. Run the reference-label linking baseline on sequence `01`: `ctc run --sequence 01 --config configs/baseline.yaml`.
4. Evaluate CTC-format output for the held-out sequence `02` with the official CTC evaluation software. Save metrics, config, code revision, and runtime under `results/` (ignored by git).
5. Define and run a bounded NAS/search space only after recording the baseline. Compare on validation sequence `02`; preserve the best candidate and its full search history.
6. If the end-to-end score does not improve, narrow work to a segmentation or linking subproblem. If it does improve, repeat with more seeds/sequences and then higher fidelity.

See [`docs/experiment-plan.md`](docs/experiment-plan.md) for the initial protocol and known limitations.

To reproduce the published Ultrack CTC submission, use [royerlab/ultrack_CTC_submission](https://github.com/royerlab/ultrack_CTC_submission). Its documented setup requires Docker, an NVIDIA GPU with at least 12 GB of memory, and a Gurobi Web License Service license. The local quick baseline here does not reproduce that pipeline.

## Repository layout

- `configs/`: versioned baseline and search-space definitions.
- `src/ctc_ultrack/`: dataset handling, baseline runner, and result recording.
- `scripts/`: thin command-line entry points.
- `data/`: downloaded datasets (ignored by git).
- `results/`: run artifacts and metrics (ignored by git).

Dataset files and generated results should not be committed.
