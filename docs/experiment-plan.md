# Initial experiment plan

## Question

Can tuning the ultrack linking/tracking configuration improve Cell Tracking Challenge tracking performance on a held-out sequence, when supplied with the same reference segmentation labels?

## Data split and leakage controls

Use the DIC-C2DH-HeLa training archive. Sequence `01` is the initial development run; sequence `02` is held out for validation. Do not inspect validation metrics while choosing the baseline or search space. This is a small, single-dataset pilot and does not establish generalization to other cell types or imaging modalities.

Never use the challenge test set for tuning. Use it only for a final locked evaluation if the team later enters/submits to the challenge.

## Baseline definition

The quick local runner reads `*_GT/SEG/man_seg*.tif` label images and passes the time-first label stack to Ultrack's labels input. It exports CTC result masks/lineage, runs available official DET/SEG/TRA evaluators, and records the resolved config, package versions, input fingerprint, and runtime in a unique run directory. This is a reference-mask linking baseline, not a reproduction of the published Ultrack CTC submission and not an end-to-end segmentation baseline. To reproduce their submission, follow the dedicated [submission repository](https://github.com/royerlab/ultrack_CTC_submission), which documents Docker, an NVIDIA GPU with at least 12 GB of memory, and a Gurobi WLS license.

For reproducible trials, give every run a separate ultrack working database, then store the fully resolved configuration, package versions, git revision, wall time, stdout/stderr, and output labels/tracks for each sequence.

This isolates the tracking/linking stage. It does not evaluate image segmentation quality because the baseline is given reference segmentations. A full-pipeline result will need a declared segmentation model and its own fixed settings.

## Evaluation

Use the official CTC evaluation software against the matching sequence ground truth. Report `TRA` and `SEG` independently; do not collapse them into one number for model selection. Store raw evaluator output and command lines in the run record. Treat `TRA` as the primary objective for this reference-segmentation linking study.

## Search and fidelity

First verify the baseline and output formatting. Then run the small, versioned search space in `configs/search-space.yaml` on sequence `01`, selecting configurations without using sequence `02`. Evaluate the selected configuration once on sequence `02`. If there is a repeatable improvement, broaden seeds and training sequences before increasing compute. If not, diagnose whether tracking or segmentation limits performance and focus on that component.

Do not call this neural architecture search (NAS) until the search actually varies a learned model architecture. The initial proposed parameter sweep is tracking hyperparameter optimization.

## Data acknowledgement

Follow the current CTC image use conditions. Publications using CTC datasets should cite the CTC paper and acknowledge the Cell Tracking Challenge as the data source.
