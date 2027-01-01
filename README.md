# imagecategorizer

![CI](https://github.com/fazrigading/imagecategorizer/actions/workflows/ci.yml/badge.svg)
[![Release](https://img.shields.io/github/v/release/fazrigading/imagecategorizer?style=flat-square&logo=github&color=5E6AD2)](https://github.com/fazrigading/imagecategorizer/releases)
[![PyPI](https://img.shields.io/pypi/v/imagecategorizer?style=flat-square&logo=pypi&logoColor=white&color=3775A9)](https://pypi.org/project/imagecategorizer/)
![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Flet](https://img.shields.io/badge/Flet-1.2.3-E91E63?style=flat-square&logo=flutter&logoColor=white)
![Platforms](https://img.shields.io/badge/Platforms-Linux%20%7C%20Windows%20%7C%20Web-2EA44F?style=flat-square)
![Packages](https://img.shields.io/badge/Packages-AppImage%20%7C%20deb%20%7C%20rpm%20%7C%20tar.gz%20%7C%20exe-4B5563?style=flat-square)
[![License](https://img.shields.io/badge/License-PolyForm%20Noncommercial%201.0.0-orange?style=flat-square)](LICENSE)

Fast single-image triage for classification datasets: open a folder,
categorize one photo at a time with the keyboard, and files land in
per-category subfolders. Built with Python 3.13+, [Flet](https://flet.dev)
1.2.3, and Pillow the same codebase runs as a desktop window or a
single-client web app.

## Install

Prebuilt binaries are published on the
[Releases](https://github.com/fazrigading/imagecategorizer/releases) page:
- **Windows**: `.exe`
- **Linux**: `.AppImage`, `.deb`, `.rpm`, and `.tar.gz`

Don't want to waste time? If you already installed **Python 3.13+**, 
you can do:

```bash
pip install imagecategorizer

# Run on Desktop
imagecategorizer

# Run on Web
imagecategorizer --web
```

From a source checkout with `uv`:

```bash
uv run python main.py
uv run python main.py --web
```

(`flet run main.py` and `flet run --web main.py` work the same way.)

> **Linux note:** On some Linux setups, Flutter's Impeller renderer shows a
> black window. This app disables Impeller automatically on Linux desktop
> (`FLET_NO_IMPELLER=true` in `src/imagecategorizer/__main__.py` and
> `impeller = false` under `[tool.flet.linux]` in `pyproject.toml`).

## Interface & Keyboard

- **Header bar**: `File / Edit / View / Help` menus (left), progress counter
  with bar (center), clickable folder pill and theme toggle (right).
- **Center stage**: neutral dark viewing canvas with zoom/pan/rotate
  toolbar, empty state ("Open directory"), and finished summary with
  per-category counts and undo.
- **Right sidebar**: hotkey-badged category buttons + `+ Add`, `Skip` /
  `Undo`, `Move` / `Copy` segmented toggle, `Include subfolders` switch,
  and `Filter` input.
- **Bottom strip**: scrollable thumbnail queue with tooltips, selected
  border, and queue status.
- **Metadata panel**: collapsible key/value badge strip toggled with `i` or
  `View -> Show metadata`.

| Key | Action |
|-----|--------|
| **1–9** | Assign the current image to category N |
| **s** | Skip (leave in place, move on) |
| **u** | Undo the last action (move reverts; copied file is deleted) |
| **r** | Rotate the display 90° clockwise (display only, resets zoom) |
| **i** | Toggle the metadata strip |
| **f** | Focus the filter field (narrow thumbnail strip by filename) |

Known quirk: while the filter field (or a dialog input) has keyboard
focus, page-level shortcuts above still fire in Flet 1.x. Click outside
the input to blur it before using single-key shortcuts.

## Storage

- **App-wide preferences**: `~/.imagecategorizer/settings.json`
  - Keys: `categories`, `mode`, `subfolders`, `theme`, `last_dir`,
    `rename_pattern`
- **Per-directory session progress**: `<source_dir>/.imagecategorizer-state.json`
  (cursor position and processed list), so closing and reopening resumes
  where you stopped.

`rename_pattern` is power-user only (no UI): a Python format string
applied when organizing files, e.g. `"{category}_{idx:04d}{ext}"` turns
`photo.jpg` into `infected_0001.jpg`. Valid fields: `category`, `idx`,
`ext`.

## Web Mode Caveat

In web mode, file and directory access resolve on the machine serving the
app, not the browser's machine, and the native directory picker is
disabled (type a server path in the header or open the app with a saved
`last_dir`). Web mode is single-client only.

## Development & Documentation

```bash
uv sync
ruff check src/imagecategorizer tests
pytest -v
```

- [Architecture](docs/architecture.md)
- [Development Guide](docs/development.md)
- [Contributing](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)

## License

Licensed under the [PolyForm Noncommercial License 1.0.0](LICENSE).
