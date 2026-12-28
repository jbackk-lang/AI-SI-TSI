# v0.4 — action correspondence audit

Date: 2026-11-15

## Inspected sources
- Belzi `archive/MINIMAL_CORE_RUNTIME_AUDIT.md` and `archive/MINIMAL_CORE_DESIGN.md` (GitHub).
- GIA-TIMDR `research/chronoproces/README.md` (GitHub).
- Locally retained v0.3 adapter, workflow bridge, demo and tests.

Belzi audit reports `WorkflowRunner` executes explicit 1–32 step plans with
independent step verifiers and `read_only` effects. The precise implementation
of its runner is in an archived ZIP and was not available as a standalone
GitHub code-search result for this iteration. Therefore no claims about
production method signatures or full API compatibility are made.

## New guard
- Single-step `inspect` mapped to sole formal action `inspect`.
- No side effects; reject unknown fields and multi-step workflows.
- Preserve model, workflow and binding SHA-256 audit identifiers.
- Simulation-only admission; no real executor callback.
- 10 new unit tests; entire local suite 34/34 passing.

## Remaining proof obligations
1. Recover and inspect exact `WorkflowRunner` source/API and version.
2. Show each real step implements the declared abstract transition relation,
   including failures, nondeterminism, observations and timeouts.
3. Preserve step-level independent verification and authorization.
4. Expand to multi-step plans using explicit plan-position product states.
5. Reconcile diagnosis labels (current vs immutable origin) for each domain.
6. Independent validation and held-out real-runtime regression testing.

No repository, model weight, manifest, or physical device was modified.
