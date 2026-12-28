# TSI manager: bounded experimental trial

New learned task router using the frozen TSI name encoder. Separate candidate;
existing active checkpoints and configuration must remain byte-identical.

Five intents: solve, solve and plot, plot, clarify, unsupported. Expressions and
plot bounds are supplied explicitly as structured inputs. This experiment does
not claim natural-language expression extraction, autonomous planning, arbitrary
tool selection, or general out-of-distribution detection.

Training budget: 200 updates, seed 15102026, AdamW 0.002, batch 48.
Checkpoint selection: best development accuracy, tie broken by development CE.
Final sets are frozen before initialization and evaluated only after selection.
Report separately: held combinations, new phrasings, challenge/OOD cases, and
real validator task executions. No activation or automatic further training.

Every update saves model, optimizer, Python/Torch/sampler RNG, last batch,
fixture SHA and frozen source SHAs. Existing artifacts are never overwritten.
