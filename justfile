# Windows runs recipes in PowerShell, so no `sh` is needed on PATH; Linux keeps its default shell
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

# 6 test workers unless PYTEST_WORKERS is set; scripts/ci_gates.py sets it from the load (R2270)
pytest_workers := env_var_or_default("PYTEST_WORKERS", "6")

# 1 failure stops a run; the landing sweep sets 20 (R4337, trial)
maxfail := env_var_or_default("PYTEST_MAXFAIL", "1")

# the cloud recipes ask this PC for a slot first and fall back to Google Compute; FRANSYS_RUNNER=gce forces the cloud (decision 0643, R4200)
export FRANSYS_RUNNER := env("FRANSYS_RUNNER", "local")

check:
    uv run python internal/scripts/okr_record.py cpu check -- just _check

_check:
    uv run ruff check .
    uv run ruff format --check .
    uv run lint-imports
    # ty keyed by the cwd's real case, resolved in Python so no recipe needs sh
    uv run python scripts/ty_check.py

# dead code sweep: confidence 60 for every package, whitelist.py fed to every line
dead-code:
    uv run vulture packages/fransys-model/src packages/fransys-kernel/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys-layout/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys-parts/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys-reports/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys-kicad/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys-wago/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys-overview/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys-author/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys-pdf/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys-render/src whitelist.py --min-confidence 60
    uv run vulture packages/electrical-symbols/src whitelist.py --min-confidence 60
    uv run vulture packages/fransys/src whitelist.py --min-confidence 60 --ignore-names __getattr__,__dir__  # R1758: PEP 562 module hooks; the flag replaces [tool.vulture] ignore_names, which only fransys_model enums need

# electrical-symbols: regenerate the tracked build/ and src/electrical_symbols/bundle.json
build-electrical-symbols:
    uv run python packages/electrical-symbols/scripts/write_version.py
    uv run symdef build packages/electrical-symbols

# the full suite; electrical-symbols, fransys-kernel, fransys-model, fransys-layout, fransys-parts,
# fransys-author and the reports, kicad, wago, overview and pdf output packages and
# the fransys facade are measured in the same run; each has a fixed 95% floor in coverage-floors.toml
cov:
    uv run pytest -n {{pytest_workers}} --maxfail={{maxfail}} --ignore-glob='tests/test_ratchet_*.py' --cov=electrical_symbols --cov=fransys_model --cov=fransys_kernel --cov=fransys_layout --cov=fransys_el --cov=fransys_parts --cov=fransys_author --cov=fransys_reports --cov=fransys_kicad --cov=fransys_wago --cov=fransys_overview --cov=fransys_pdf --cov=fransys_render --cov=fransys --cov-report=json:.fransys/coverage.json --durations=20

# the gates run side by side and print as blocks in this order: check, dead-code, cov, the coverage
# floors, lean hard, enforce, report (AW14); the exit code is the first failing gate's
ci:
    uv run python internal/scripts/okr_record.py cpu ci -- just _ci

_ci:
    uv run python scripts/ci_gates.py

# dry run by default: list the d.series-style verb calls of a Design-bound name under PATH that become fr.series; --apply writes (AD2, R4634; moving-to-0.24.md)
fr-verbs *ARGS:
    uv run python internal/scripts/fr_verbs.py {{ARGS}}

fmt:
    uv run ruff format .
    uv run ruff check --fix .

# tests only: local, one process, when the named test files are estimated at 300 s or less and vmstat shows no swap IO, else in parallel on a fresh cloud spot instance (decision 0134, R3147); ARGS narrows them (paths, -k, ...).
# The line RUN-LOCAL says which; no silent fallback; PYTEST_WORKERS applies to the local `just ci` only
[positional-arguments]
test *ARGS:
    uv run python internal/scripts/run_local.py "$@"

# rewrite the tracked model, layout, render and listing goldens on a work branch, then their diff stat; refused on main
regen-goldens *PKG:
    uv run python scripts/regen_goldens.py {{PKG}}

# just api PACKAGE: prints one package's API surface, built on demand, never stored;
# read this before another package's source
api PACKAGE:
    uv run python scripts/lean_api.py {{PACKAGE}}

# the docs site (experimental): stages into .fransys/site-src/, builds strict into .fransys/site/
site EXAMPLES_DIR:
    uv run --group site python internal/scripts/build_site.py --root . {{EXAMPLES_DIR}}

# the maintainers' own recipes live in internal/; the public export leaves that folder out (PM12)
import? 'internal/internal.just'
