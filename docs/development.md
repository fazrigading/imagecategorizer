# Development Guide

## Prerequisites

- Python **3.13+**
- [uv](https://docs.astral.sh/uv/) (recommended) or `pip`

## Setup

Using `uv`:

```bash
uv sync
```

Using `pip`:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e . ruff pytest
```

## Running the App

Desktop mode:

```bash
uv run python main.py
# or
uv run imagecategorizer
```

Web mode (single client; paths resolve on the server machine):

```bash
uv run python main.py --web
```

Via Flet CLI:

```bash
uv run flet run main.py
uv run flet run --web main.py
```

If you need to force Skia manually on Linux desktop:

```bash
FLET_NO_IMPELLER=true uv run python main.py
```

(This is enabled automatically in `src/imagecategorizer/__main__.py` and `[tool.flet.linux]` in `pyproject.toml`.)

## Testing & Linting

Run linter:

```bash
ruff check src/imagecategorizer tests
```

Run tests:

```bash
pytest -v
```

`tests/test_ui_structure.py` checks:
- Public UI builder exports remain callable.
- `src/imagecategorizer/controller.py` stays free of `import flet`.
- Empty, loaded, broken-thumbnail, and finished UI states serialize cleanly with Flet's `msgpack` protocol.

## Packaging & Releases

Pushing a tag matching `v*` triggers `.github/workflows/release.yml`, which builds and publishes:

- **PyPI**: source distribution and wheel (`python -m build` + trusted publishing).
- **Windows**: `imagecategorizer.exe` via `flet pack -y -n imagecategorizer main.py`.
- **Linux**: built once with `flet pack -y -n imagecategorizer main.py` and repackaged into:
  - `ImageCategorizer-x86_64.AppImage` (`appimagetool`)
  - `imagecategorizer-<version>-linux-x86_64.tar.gz`
  - `imagecategorizer_<version>_amd64.deb` (`dpkg-deb`)
  - `imagecategorizer-<version>-1.x86_64.rpm` (`rpmbuild`, stripping disabled to protect the PyInstaller binary)

All `flet pack` invocations pass `-y` (`--yes`) so CI never stalls on `build/` or `dist/` cleanup prompts.
