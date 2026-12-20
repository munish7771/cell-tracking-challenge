# Baseline run: raw-20261219T202601Z

- Dataset/sequence: `DIC-C2DH-HeLa/01`
- Frames: 84 (512 × 512)
- Runtime (tracking and export): 1991.23 s
- Git revision: `unknown`

Ultrack input: Raw images were processed with Ultrack detect_foreground and robust_invert defaults; this is a classical end-to-end baseline, not a learned segmentation model.

## CTC metrics

| Metric | Score/status |
|---|---|
| DET | 0.000000 |
| SEG | 0.000000 |
| TRA | 0.000000 |

## What to inspect next

- Use saved foreground/contour inputs and per-stage logs to localize any segmentation or tracking errors.
- Install py-ctcmetrics so ctc_evaluate is on PATH, then rerun evaluation.

Full configuration and logs: `/mnt/vast-kisski/home/munish.sharma/u36258/cell-tracking-challenge/results/DIC-C2DH-HeLa/01/raw-20261219T202601Z`
