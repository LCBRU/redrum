# Agent Guidelines

## Project

REDRum is a Python CLI that selects a REDCap ZIP archive and server, extracts
the release, and deploys it with `scp`.

- Target Python: 3.14
- Package and tool manager: uv
- CLI entry point: `redrum = redrum.cli:main`
- Runtime dependencies: rich, looseversion, and platformdirs

## Working in the Repository

- Make small, complete changes that preserve the interactive CLI behavior.
- Keep changes consistent with the existing module layout under `redrum/`.
- Use ASCII unless an existing file or format requires Unicode.
- Do not commit credentials, SSH configuration, or REDCap release archives.
- Do not change the fixed remote destination or destructive deployment behavior
  without an explicit requirement.

## Development Commands

```bash
uv python install 3.14
uv sync
uv run redrum
uv run pytest
uv run ruff check .
uv run ty check
```

Use `uv run ...` for all project commands so dependencies come from the uv
environment.

## Validation

- Run the smallest relevant tests after changing behavior.
- If test files do not cover the change, add focused pytest cases.
- Run `uv run ruff check .` and `uv run ty check` before completing code
  changes.
- Check `git diff --check` and review the final diff.
