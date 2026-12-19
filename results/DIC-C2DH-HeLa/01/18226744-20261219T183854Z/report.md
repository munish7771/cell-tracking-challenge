# Baseline run: 18226744-20261219T183854Z

- Dataset/sequence: `DIC-C2DH-HeLa/01`
- Frames: 84 (512 × 512)
- Runtime (tracking and export): 139.45 s
- Git revision: `unknown`

Ultrack input: per-frame CTC TRA reference masks. This is an oracle-mask tracking diagnostic, not an end-to-end segmentation benchmark.

## CTC metrics

| Metric | Score/status |
|---|---|
| DET | unavailable |
| SEG | unavailable |
| TRA | unavailable |

## What to inspect next

- This experiment does not measure image-to-segmentation quality because reference masks are inputs.
- Use the run time and Ultrack's logged stage output to assess whether linking/solving is computationally costly.
- Install/configure all official CTC DET, SEG, and TRA evaluators and rerun for comparable scores.

Full configuration and logs: `/mnt/vast-kisski/home/munish.sharma/u36258/cell-tracking-challenge/results/DIC-C2DH-HeLa/01/18226744-20261219T183854Z`
