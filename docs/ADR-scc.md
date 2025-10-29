# ADR: Integrate `scc`, retain Radon, and modularize `loc_treemap`

## Status
Accepted — implementation completed across commits:

- `feat: swap radon for scc`
- `feat: add dual backend support and benchmarks`
- `feat: auto-select fastest metrics backend`
- `refactor: major refactor to break up mega-file`
- `fix: tidy typing and CLI docstring`

## Context

The original `loc_treemap` relied exclusively on Radon for code metrics. That approach had two key drawbacks:

1. **Performance:** Radon processes files in pure Python and becomes noticeably slow on large repositories. An initial smoke run across repos such as `langchain` took ~10 seconds per metric.
2. **Feature Lock-In:** Radon is required to support Logical Lines of Code (LLOC). Replacing it outright would regress functionality.

`Scc` (a Go-based tool) promises a ~10×–70× speed-up on line counting and provides additional metrics like comment and blank counts, but it lacks LLOC.

## Decision

1. **Integrate `scc` via subprocess with JSON output** to take advantage of its performance.
2. **Keep Radon alongside `scc`**:
   - Radon remains the only backend that supports `--metric lloc`.
   - Users without `scc` still have a working default (Radon ships as a dependency).
3. **Auto-select backend**:
   - If `scc` is on `PATH`, use it for metrics other than LLOC.
   - Otherwise fall back to Radon.
   - CLI/environment overrides (`--backend`, `LOC_TREEMAP_BACKEND`) remain available.
   - Requests for `--metric lloc` automatically fall back to Radon, even when `scc` is installed.
4. **Modularize the codebase**:
   - Split the former monolithic `src/loc_treemap/loc_treemap.py` into:
     - `backends/` (`scc_runner.py`, `radon_runner.py`, `base.py`)
     - `analyzer.py` (backend selection, fallback logic, public `analyze_directory`)
     - `cli.py` (argument parsing, new `--show-default-backend`)
     - `treemap.py` (Plotly figure construction)
     - `utils.py` (shared helpers for directory traversal/exclusion)
     - Slimmed `loc_treemap.py` (CLI entry point + exports)
   - Update `__init__.py` to expose the high-level API.
5. **Document the behaviour**:
   - README now highlights the dual-backend setup and automatic selection.
   - CLI `--help` banner calls out the performance tip and LLOC requirement.

## Implementation Highlights

1. **Initial integration**: replaced Radon calls with a single `scc` run, parsed JSON results, and observed up to 75× speed-ups.
2. **Benchmark harness**: added `benchmarks/run_benchmarks.py` to compare Radon vs `scc` across real repositories.
3. **Dual backend abstraction**:
   - Introduced a `MetricsRunner` ABC.
   - Implemented `RadonRunner` and `SccRunner`.
   - Added automatic backend selection and LLOC fallback.
4. **Refactor**: reorganized code into modules for clarity and future extensibility.
5. **Final polish**: CLI now offers `--show-default-backend`. `loc_treemap` exports the new analyzer functions, enabling re-use by external callers. Typing cleaned up for static analysis.

## Benchmarks

Captured under `benchmarks/runs/20251029T063310Z-smoke.json` (summary):

| Repo        | Metric | Radon (s) | scc (s) | Speed-up |
|-------------|--------|-----------|---------|----------|
| antipasta   | sloc   | 0.28      | 0.04    | ×8.2     |
| antipasta   | loc    | 0.25      | 0.02    | ×13.6    |
| trackignore | sloc   | 0.02      | 0.01    | ×2.4     |
| langchain   | sloc   | 9.68      | 0.40    | ×24.2    |
| langgraph   | sloc   | 3.10      | 0.04    | ×77.5    |

Notes:
- Minor differences in totals reflect duplicate-file handling: `scc` deduplicates, Radon counts duplicates.
- LLOC remains Radon-only.

## Alternatives Considered

- **Replace Radon entirely:** faster but breaks LLOC; rejected.
- **Bundle `scc` binary:** maintenance burden (cross-platform builds, licensing) outweighs benefits; kept as an optional install.
- **Leave monolithic file:** hampers maintainability and future backend additions; refactor preferred.
- **Rewrite analyzer in Rust:** out of scope; significantly larger effort with packaging complexity.

## Consequences

### Positive
- Dramatically improved performance for large codebases when `scc` is installed.
- Retained full feature coverage (LLOC).
- Cleaner project structure for maintenance and future contributions.
- Benchmarks now reusable for regression tracking.

### Negative / Follow-ups
- Users still must install `scc` separately (documented via README, CLI tip).
- Some metric totals differ slightly between backends due to duplicate handling—communicated in ADR and README notes.
- Additional modules require expanded testing (follow-up task: unit tests per backend and analyzer).

## Future Work

- Expand unit test coverage for each module and backend.
- Explore multi-language visualizations (color-by-language, multiple treemaps).
- Consider auto-downloading or guide for installing `scc`.
- Add caching of `scc` results for repeated runs on large repos.

