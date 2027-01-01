# Contributing

Thanks for contributing to `imagecategorizer`!

## Getting Started

1. Fork the repository and create a branch from `main`.
2. Set up the environment following [docs/development.md](docs/development.md).
3. Keep changes focused and minimal. Do not refactor unrelated modules.

## Code Guidelines

- **Python version**: target Python 3.13+ (`requires-python = ">=3.13"`).
- **Layering**: keep `model.py`, `categorizer.py`, `metadata.py`, `settings.py`, and `controller.py` free of Flet imports. Put all UI code under `src/imagecategorizer/ui/`.
- **Flet 1.2.3 safety**:
  - Pass `src=b""` with `visible=False` instead of `src=None` on `ft.Image`.
  - Pass `ft.Border` (not `ft.BorderSide`) to `ft.Container.border`.
  - Use `TextButton.content` and `TextField.error`.
  - Attach services like `ft.FilePicker` to `page.services`.
- **Tests**: add or update tests under `tests/` for behavior changes.

## Before Opening a Pull Request

Run both checks locally:

```bash
ruff check src/imagecategorizer tests
pytest -v
```

For UI changes, verify both desktop (`uv run python main.py`) and `--web` modes when possible, including light and dark themes.

## Commit Messages

Use clear, imperative summaries (Conventional Commits encouraged, e.g. `fix: ...`, `feat: ...`, `docs: ...`, `ci: ...`).

## Reporting Issues

Include:
- OS and display server (Windows, macOS, Linux X11/Wayland)
- Python and Flet versions
- Command used (`main.py`, `--web`, AppImage, deb, rpm, or exe)
- Exact terminal output or traceback

## License

By contributing, you agree that your contributions will be licensed under the same license as the repository (`LICENSE`).
