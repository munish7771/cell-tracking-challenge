#!/usr/bin/env bash
#SBATCH --partition=kisski
#SBATCH --account=kisski-celltrack-ai
#SBATCH --qos=normal
#SBATCH --job-name=ctc-hela-baseline
#SBATCH --time=02:00:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --output=logs/ctc-%j.out
#SBATCH --error=logs/ctc-%j.err

set -euo pipefail

# Submit from the repository root with:
#   mkdir -p logs
#   sbatch scripts/gwdg/baseline.sbatch
# Set your project account/partition using the options required by your GWDG island.

REPO_DIR="${SLURM_SUBMIT_DIR:?Submit this job from the repository root}"
cd "$REPO_DIR"

if [[ ! -x .venv/bin/ctc ]]; then
    echo "Missing .venv/bin/ctc. Create the environment and install this project before submitting." >&2
    exit 2
fi
if [[ ! -d data/DIC-C2DH-HeLa/01_GT/TRA ]]; then
    echo "Missing CTC training data. Run 'ctc download' before submitting." >&2
    exit 2
fi

RUN_ID="${SLURM_JOB_ID:-manual}-$(date -u +%Y%m%dT%H%M%SZ)"
.venv/bin/ctc run --sequence 01 --config configs/baseline.yaml --run-name "$RUN_ID" --mode raw
