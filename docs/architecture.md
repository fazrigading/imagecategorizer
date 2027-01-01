# Architecture

`imagecategorizer` is a single-image triage app built with Python 3.13+, [Flet](https://flet.dev) 1.2.3, and Pillow. It runs the same codebase as a desktop window or a single-client web app.

## Repository Layout

```text
.
├── main.py                         # Source-checkout launcher calling imagecategorizer.__main__.main
├── pyproject.toml                  # Project metadata, uv_build config, [tool.flet.linux] settings
├── src/
│   └── imagecategorizer/
│       ├── __init__.py             # Package version (__version__)
│       ├── __main__.py             # CLI entry point (desktop vs --web, Linux Impeller guard)
│       ├── model.py                # Pure SessionModel (image list, cursor, processed set, mode)
│       ├── categorizer.py          # File move/copy, rename pattern formatting, undo stack
│       ├── controller.py           # Framework-free orchestration layer between UI and core logic
│       ├── metadata.py             # Image dimensions, format, file size, and EXIF extraction
│       ├── settings.py             # Global preferences and per-directory resume state I/O
│       └── ui/
│           ├── app.py              # Flet shell: header, right sidebar, thumbnail strip, dialogs
│           └── imagearea.py        # Viewing canvas: zoom, pan, rotate, empty & finished states
├── tests/                          # Unit tests and Flet UI structure / serialization smoke tests
├── docs/                           # Developer docs and design plans
└── .github/workflows/              # CI (ruff + pytest) and Release (PyPI, exe, AppImage, deb, rpm, tar.gz)
```

## Layering & Responsibilities

- **Pure domain layer** (`model.py`, `categorizer.py`, `metadata.py`, `settings.py`): no Flet imports. Handles image filtering, move/copy filesystem operations, rename formatting (`{category}_{idx:04d}{ext}`), undo logging, and JSON persistence.
- **Controller** (`controller.py`): framework-free glue owned by the UI session. Exposes actions (`open_directory`, `categorize`, `skip`, `undo`, `add_category`, `rename_category`, `remove_category`) and read helpers (`current_image`, `thumbnails`, `count_categories`, `describe_current`). Kept Flet-free (enforced by `tests/test_ui_structure.py`).
- **UI layer** (`ui/app.py`, `ui/imagearea.py`): builds Material 3 controls with Flet 1.2.3. Single-session module state (`_state`) holds control references for targeted updates without rebuilding the page tree.

## Data Flow

1. `main_page(page)` loads `~/.imagecategorizer/settings.json`, constructs `Controller(cfg)`, applies the Material 3 theme (`system` default), and builds the header, center stage + metadata strip, right sidebar, and bottom thumbnail strip.
2. Opening a directory populates `SessionModel`, restores `.imagecategorizer-state.json` (cursor and `processed` set) if present, and creates a `Categorizer`.
3. Keyboard events (`1–9`, `s`, `u`, `r`, `i`, `f`) and sidebar buttons invoke `Controller` methods, which persist settings and per-directory state on each mutation, then call `_refresh(page, controller)`.
4. `imagearea.refresh(controller)` switches between three states: empty (no directory), active image (zoom/pan/rotate canvas), and finished (per-category summary and undo).

## Persistence

- **Global settings**: `~/.imagecategorizer/settings.json` (`categories`, `mode`, `subfolders`, `theme`, `last_dir`, `rename_pattern`).
- **Per-directory progress**: `<source_dir>/.imagecategorizer-state.json` (`cursor`, `processed`).

## Platform & Flet 1.2.3 Notes

- **Linux desktop renderer**: Flutter's Impeller (`OpenGLESSDF`) fails to produce frames on some Linux setups (`Timed out waiting for subsurface frame`). `__main__.py` sets `FLET_NO_IMPELLER=true` on Linux desktop runs, and `pyproject.toml` sets `[tool.flet.linux] impeller = false` for `flet run` / `flet build`.
- **Control contracts**:
  - `ft.Image.src` is non-nullable (`str | bytes`); hidden/empty images use `src=b""` with `visible=False`.
  - `ft.Container.border` requires `ft.Border` (e.g. `ft.Border.all(...)`), not `ft.BorderSide`.
  - `ft.TextButton` uses `content` (not `text`), and `ft.TextField` uses `error` (not `error_text`).
  - `ft.FilePicker` is a service attached to `page.services`, not `page.overlay`.
- **Keyboard focus limitation**: page-level keyboard events fire even while the Filter `TextField` or a dialog input is focused; users must click outside the input to resume single-key shortcuts.
- **Web mode**: single-client only (`_state` is module-level). File paths resolve on the server machine and the native directory picker is disabled.
