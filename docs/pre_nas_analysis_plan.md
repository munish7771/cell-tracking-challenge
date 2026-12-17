# Pre-NAS Ultrack Bottleneck Analysis Plan

## Goal

Identify which part of the Ultrack pipeline most limits performance or practical use on a Cell Tracking Challenge (CTC) dataset before investing in neural architecture search (NAS).

The outcome should be a measured, reproducible diagnosis and a narrowly defined NAS target (if a learned component is actually the bottleneck). Do not begin architecture search until this analysis is complete.

## Scope and guardrails

- Start with `DIC-C2DH-HeLa`, the smallest listed real 2D CTC training download (37 MB).
- Use training sequence `01` for development and sequence `02` as held-out validation. Do not select thresholds, models, or hypotheses by repeatedly checking sequence `02`.
- Do not use the CTC test set for development or model selection.
- Compare the same sequence, frames, preprocessing, hardware, and evaluation implementation across runs.
- Keep the CTC reference annotations out of the model inputs. Ground truth is for evaluation and explicitly labeled diagnostic experiments only.
- The current repo runner uses reference segmentation labels as input. That is useful for isolating linking, but it does not measure Ultrack's image-to-segmentation stage and is not the full-pipeline baseline described below.

## Pipeline stages to diagnose

Treat the pipeline as four measurable stages:

1. **Input preparation:** normalization, registration, and generation of foreground and contour maps.
2. **Candidate segmentation:** construction and pruning of Ultrack's hierarchical segmentation hypotheses.
3. **Candidate linking:** generation and scoring of possible associations across frames.
4. **Global selection:** ILP solving for a temporally consistent set of segments and links.

Ultrack's output couples these stages, so a bad final score alone does not identify a bottleneck. Use stage timings, intermediate artifacts, and controlled input substitutions to localize the cause.

## Phase 0: Make the experiment runnable and auditable

Before interpreting results, implement or verify all of the following in the experiment harness:

- Load raw `01`/`02` image sequences and the correct CTC training annotations.
- Run a real image-to-tracking pipeline. Explicitly record how foreground and contour inputs are generated; begin with a documented Ultrack-supported baseline, not a hidden default.
- Give each run its own Ultrack database and scratch directory. Never reuse a database across configurations.
- Export results in CTC format with `ultrack.core.export.to_ctc` or the supported current equivalent.
- Evaluate with the official CTC DET, SEG, and TRA executables; save commands and raw logs.
- Record configuration, random seed, dataset/sequence/frame range, package versions, git revision, machine/GPU, peak memory if available, runtime by stage, exit status, and output paths.
- Save intermediate foreground, contour, candidate, link, and final-result artifacts where feasible. Large derived artifacts may remain untracked under `results/`.

Do not treat a run as a baseline if CTC evaluation fails or the result files do not match the required naming and lineage conventions.

## Phase 1: Establish a fixed full-pipeline baseline

1. Download the CTC **training** archive and verify the sequence layout and frame ordering.
2. On sequence `01`, run Ultrack end to end from raw images with a fixed input-generation procedure and documented default or published configuration.
3. Export CTC results and evaluate DET, SEG, and TRA against sequence `01` training annotations. This is a pipeline sanity check and development measurement, not an unbiased generalization estimate.
4. Run the exact frozen configuration once on sequence `02` and report its DET, SEG, and TRA as held-out validation.
5. Repeat each fixed configuration at least three times only if there is run-to-run nondeterminism; otherwise one deterministic run is enough for the initial diagnosis. Keep all repeat seeds fixed and recorded.

Report frame-level or event-level errors alongside aggregate metrics where practical. Do not infer the cause from a single combined score.

## Phase 2: Characterize errors and resource cost

For each sequence, create a compact run report with:

| Category | Measurements |
| --- | --- |
| Segmentation | CTC SEG; object count; missed, split, merged, and boundary-error examples |
| Detection | CTC DET; false positives and false negatives; objects entering/leaving the field of view |
| Tracking | CTC TRA; identity switches, broken tracks, incorrect divisions, and missed links |
| Candidate generation | candidate segment count per frame; count before/after pruning; time and peak memory |
| Linking | candidate edge count; time and peak memory; distribution of candidate displacement/overlap |
| Solver | ILP variables/constraints if available; solver, objective, gap/status, time and memory |
| Whole run | total wall time, hardware, software versions, and output size |

Visually inspect a stratified sample of errors: easy frames, crowded frames, divisions, image borders, and the worst metric cases. Save representative overlays and connect each example to frame number and run ID.

## Phase 3: Run controlled diagnostic substitutions

Run the following on development sequence `01`. These are diagnostic experiments, not claims about deployable performance. Use isolated run databases and identical evaluation.

### A. Linking ceiling with reference segmentations

Feed CTC reference segmentation labels to Ultrack and evaluate TRA/DET. This estimates how well the linking and global selection stages work when instance masks are supplied. Report SEG separately and state that it is supplied by the reference labels; it is not an end-to-end segmentation score.

Compare this result with the full-pipeline baseline:

- A large TRA improvement under reference labels suggests image-to-segmentation or candidate quality is limiting the full pipeline.
- Low TRA even with reference labels points toward association scoring, motion handling, division modeling, or global selection.

This is an oracle diagnostic and must never be presented as a fair end-to-end model score.

### B. Segmentation ceiling / sensitivity

Where the Ultrack API and annotation format allow a valid input, run a fixed set of alternative segmentation inputs: the baseline input, one established off-the-shelf segmenter or CTC-provided imperfect masks, and reference labels as an oracle. Do not tune each variant against validation.

Measure whether better segmentation inputs reliably improve downstream TRA, not just SEG. If mask quality improves but tracking does not, segmentation is not the only limiting stage.

### C. Tracking parameter sensitivity

Vary one non-learned tracking parameter family at a time on sequence `01` (for example maximum link distance/gap, division and appearance/disappearance costs, and candidate pruning thresholds). Keep the search small and predeclared. This is sensitivity analysis/hyperparameter tuning, not NAS.

If modest parameter changes fix most errors, NAS is not yet justified. Freeze the selected parameters before the single held-out validation run.

### D. Runtime localization

Profile the four stages separately. If candidate generation or solving dominates time/memory while accuracy is acceptable, define the bottleneck as computational rather than predictive. A neural architecture search may be the wrong tool for that bottleneck; consider pruning, solver settings, batching, or implementation changes first.

## Phase 4: Diagnose and choose one target

Use the evidence to select exactly one first target:

| Evidence | Likely focus | Candidate next study |
| --- | --- | --- |
| Low SEG/DET from raw images; oracle masks strongly improve TRA | Input prediction or candidate segmentation | Compare/fine-tune boundary or foreground predictors; consider architecture search only for that predictor |
| Good SEG/DET; poor TRA with reference labels too | Linking / event modeling / solver objective | Linking ablation or association-model study; NAS only if there is a learned association module to search |
| Good accuracy; candidate/solver runtime or memory dominates | Scalability | Profile pruning, candidate generation, ILP formulation/solver configuration; likely not NAS first |
| Errors concentrated in motion or frame misalignment | Registration / motion cues | Controlled registration/flow study before architecture search |
| No stable bottleneck or results vary across repeats | Measurement / data issue | Improve annotation alignment, run reproducibility, or increase sample before modeling |

Do not call a result a bottleneck based only on low final TRA. The diagnosis should be supported by at least two kinds of evidence (for example, metric/error analysis plus an oracle/ablation or stage profile).

## NAS go/no-go criteria

Proceed to NAS only when all are true:

1. The target component is named and its input/output contract is fixed.
2. Error analysis and controlled substitutions support that component as a major limiting factor.
3. A learned model exists in that component (or we have a concrete, justified plan to add one); searching Ultrack's non-neural parameters is not NAS.
4. The baseline, data split, validation protocol, metric, compute budget, and search space are recorded before trials begin.
5. The search can be compared against a tuned non-NAS baseline with the same data and compute accounting.

If any condition fails, do targeted component or parameter experiments instead of NAS.

## NAS evaluation protocol, once approved by the evidence

- Search only on sequence `01` (or a training-only split derived from it); reserve sequence `02` for model selection after the search configuration has been fixed.
- Keep the CTC test set untouched until the approach and configuration are locked.
- Predefine a compute budget, search algorithm, architecture choices, training schedule, and stopping rule.
- Compare against both the fixed baseline and a reasonable manually tuned baseline.
- Report SEG, DET, and TRA, stage runtime, peak memory, parameter count, training/inference compute, and trial budget.
- Repeat the selected architecture with multiple seeds and, if improvement holds, additional training datasets before higher-fidelity evaluation.
- Treat a small gain on one 2D dataset as a pilot result, not evidence of broad generalization.

## Immediate repo work

1. Replace or clearly separate the current reference-label runner from a full raw-image pipeline runner.
2. Add per-run isolated Ultrack configuration/database paths and structured metadata output.
3. Add CTC result export and metric-evaluation wrappers.
4. Add stage timing and intermediate candidate counts/artifact logging.
5. Run the fixed baseline, inspect errors, then perform the reference-label oracle diagnostic.
6. Fill in the run report and choose one bottleneck before designing any NAS experiment.

## References

- [Ultrack documentation](https://royerlab.github.io/ultrack/)
- [Ultrack API](https://royerlab.github.io/ultrack/api.html)
- [Ultrack method paper](https://www.nature.com/articles/s41592-025-02778-0)
- [CTC 2D datasets](https://celltrackingchallenge.net/2d-datasets/)
- [CTC evaluation software](https://public.celltrackingchallenge.net/documents/Evaluation%20software.pdf)
