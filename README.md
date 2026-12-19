# Cell Tracking Challenge experiments

Reproducible experiments for evaluating [ultrack](https://github.com/royerlab/ultrack) on Cell Tracking Challenge (CTC) data, then searching for changes that improve held-out validation performance.

## First experiment

- **Dataset:** `DIC-C2DH-HeLa`, the smallest listed 2D real training download (37 MB).
- **Sequences:** `01` and `02` are kept separate. Start with `01`; reserve `02` for validation. Do not tune against the held-out sequence.
- **Baseline:** run Ultrack on raw images using its documented classical `detect_foreground` and `robust_invert` preprocessing. This is an end-to-end classical baseline, not a learned segmentation method.
- **Oracle diagnostic:** `ctc run --mode oracle` uses per-frame CTC `TRA` reference masks to isolate tracking with supplied masks. It is not fair model performance and must be reported separately.
- **Metrics:** `py-ctcmetrics` runs CTC DET, SEG, and TRA and stores scores and logs in each run record.

The official CTC page lists DIC-C2DH-HeLa training data at 37 MB and its test set at 41 MB. Download training data only for development. Follow the [CTC image use conditions](https://celltrackingchallenge.net/datasets/) and acknowledge the challenge and cite its paper in any resulting publication.

## Workflow

1. Install Python 3.10+ and create an environment: `python -m venv .venv && source .venv/bin/activate && pip install -e '.[dev]'`.
2. Download and unpack the training archive: `ctc download` (or `python -m ctc_ultrack.cli download`).
3. Install CTC evaluation support: `pip install py-ctcmetrics`.
4. Run the raw-image baseline on development sequence `01`: `ctc run --sequence 01 --config configs/baseline.yaml --mode raw`.
5. The runner saves generated foreground/contours, a CTC export, evaluation log and parsed DET/SEG/TRA scores, resolved Ultrack config, input fingerprint, and runtime under a unique `results/` run directory.
6. Inspect that run before tuning. The separate oracle diagnostic is `ctc run --sequence 01 --config configs/baseline.yaml --mode oracle`.
7. After checking sequence `01`, freeze the protocol and evaluate the selected configuration once on held-out sequence `02`. A bounded tracking parameter sweep is not neural architecture search.

See [`docs/experiment-plan.md`](docs/experiment-plan.md) for the initial protocol and known limitations.

## Run on GWDG and keep a local copy

The repository includes a basic Slurm job at [`scripts/gwdg/baseline.sbatch`](scripts/gwdg/baseline.sbatch). Create the environment and download the training data on a suitable login/data-transfer node, then submit the job from the repository root. Add the account/partition options required by your project and cluster island to the job file. Job output is written beneath `results/` and Slurm stdout/stderr beneath `logs/`.

After the job completes, pull the run artifacts to durable storage on your workstation:

```bash
ctc sync Emmy:/path/to/cell-tracking-challenge/results/DIC-C2DH-HeLa/01/ \
  --destination /path/to/persistent-storage/ctc-results
```

Replace `Emmy` with the SSH alias and remote path for your account. `ctc sync` uses `rsync` over SSH and copies run directories without deleting existing local runs. Do not treat cluster `scratch` as the only persistent copy; copy results to your workstation or an approved persistent GWDG filesystem after completion.

GWDG SSH setup, including key generation/upload and host aliases, is documented at [Connecting (SSH)](https://docs.hpc.gwdg.de/start_here/connecting/index.html). See the [SSH configuration guide](https://docs.hpc.gwdg.de/start_here/connecting/configuring_ssh/index.html) for the correct login hostname for your cluster island. The exact user, project account, partition, and storage path depend on your allocation.

To reproduce the published Ultrack CTC submission, use [royerlab/ultrack_CTC_submission](https://github.com/royerlab/ultrack_CTC_submission). Its documented setup requires Docker, an NVIDIA GPU with at least 12 GB of memory, and a Gurobi Web License Service license. The local quick baseline here does not reproduce that pipeline.

## Repository layout

- `configs/`: versioned baseline and search-space definitions.
- `src/ctc_ultrack/`: dataset handling, reference-label baseline runner, CTC export/evaluation, and result recording.
- `scripts/`: thin command-line entry points.
- `data/`: downloaded datasets (ignored by git).
- `results/`: run artifacts and metrics (ignored by git).

Dataset files and generated results should not be committed.
