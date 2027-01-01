import functools
import io
import os

import flet as ft
from PIL import Image

from imagecategorizer import __version__
from imagecategorizer import settings as settings_mod
from imagecategorizer.controller import Controller
from imagecategorizer.ui import imagearea

# Control references shared between builders and _refresh(); single session only
# (desktop or one web client) — multi-client web sharing would need keying by page.id.
_state: dict = {}

SIDEBAR_WIDTH = 280
THUMB_SIZE = 80


def main_page(page: ft.Page):
    page.title = "Gading's Image Categorizer"
    page.padding = 0
    page.spacing = 0
    cfg = settings_mod.load_settings()
    controller = Controller(cfg)
    controller.counter_mode = "simple"

    page.theme = ft.Theme(color_scheme_seed=ft.Colors.INDIGO, use_material3=True)
    page.dark_theme = ft.Theme(color_scheme_seed=ft.Colors.INDIGO, use_material3=True)
    page.theme_mode = _theme_mode(cfg.get("theme", "system"))

    _state.clear()
    _state["controller"] = controller
    _state["page"] = page

    page.on_keyboard_event = lambda e: _on_key(controller, page, e)

    open_handler = _pick_dir_and_refresh(controller, page)

    def _undo_handler(_e):
        _do_undo(controller, page)

    def _toggle_meta(_e):
        controller.meta_shown = not controller.meta_shown
        _refresh(page, controller)

    header = build_app_bar(controller, page)
    center = ft.Column(
        [
            imagearea.build_image_area(
                controller,
                on_open_dir=None if page.web else open_handler,
                on_undo=_undo_handler,
                on_toggle_info=_toggle_meta,
            ),
            build_meta_strip(controller, page),
        ],
        spacing=0,
        expand=True,
    )
    sidebar = build_sidebar(controller, page)
    body = ft.Row([center, sidebar], spacing=0, expand=True)
    thumbs = build_thumb_strip(controller, page)

    page.add(ft.Column([header, body, thumbs], spacing=0, expand=True))

    # Auto-resume: re-open last directory if it still exists
    last = cfg.get("last_dir") or ""
    if last and os.path.isdir(last):
        _handle_open_dir(controller, page, last)

    page.update()


def _theme_mode(s: str):
    return {
        "dark": ft.ThemeMode.DARK,
        "light": ft.ThemeMode.LIGHT,
        "system": ft.ThemeMode.SYSTEM,
    }[s]


def _on_key(controller, page, e):
    # Limitation (flet 1.x): page-level keyboard events fire even while the
    # Filter TextField or a dialog input has focus, and neither Page nor
    # KeyboardEvent exposes which control is focused — so 1-9/s/u/r/i/f keys
    # also fire while typing in those fields. User must blur the field first.
    c = controller
    k = e.key.lower()
    if k in "123456789":
        try:
            c.categorize(int(k) - 1)  # keys are 1-based chips, categorize is 0-based
        except Exception as exc:  # noqa: BLE001 - surfaced by snack bar
            _snack(page, f"Error: {exc}")
    elif k == "s":
        c.skip()
    elif k == "u":
        _do_undo(c, page)
        return
    elif k == "r":
        imagearea.rotate_current()
    elif k == "i":
        c.meta_shown = not c.meta_shown
    elif k == "f":
        filter_field = _state.get("filter")
        if filter_field is not None:
            filter_field.focus()
    _refresh(page, controller)


def _do_undo(controller, page):
    try:
        controller.undo()
    except Exception as exc:  # noqa: BLE001 - surfaced by snack bar
        _snack(page, f"Error: {exc}")
    _refresh(page, controller)


def _snack(page, text):
    page.show_dialog(ft.SnackBar(ft.Text(text)))
    page.update()


def _counter_text(controller):
    """Center header counter; View menu selects simple / per-category / both."""
    processed = controller.processed_count()
    total = len(controller.model.images)
    if not controller.source_dir:
        return "0 / 0"
    mode = getattr(controller, "counter_mode", "simple")
    if mode == "simple":
        return f"{processed} / {total}"
    counts, skipped = controller.count_categories()
    cats = " · ".join(f"{n}: {counts.get(n, 0)}" for n in controller.categories())
    line = f"{cats} · skip: {skipped}"
    if mode == "both":
        return f"{processed} / {total} — {line}"
    return line


def _progress_value(controller) -> float:
    total = len(controller.model.images)
    if not controller.source_dir or total == 0:
        return 0.0
    return min(max(controller.processed_count() / total, 0.0), 1.0)


def _refresh(page, controller):
    imagearea.refresh(controller)

    counter = _state.get("counter")
    if counter is not None:
        counter.value = _counter_text(controller)

    progress = _state.get("progress")
    if progress is not None:
        progress.value = _progress_value(controller)

    undo = _state.get("undo")
    if undo is not None:
        undo.disabled = not controller.can_undo()

    skip_btn = _state.get("skip_btn")
    if skip_btn is not None:
        skip_btn.disabled = not controller.source_dir or controller.finished()

    dir_text = _state.get("dir_text")
    if dir_text is not None:
        dir_text.value = _dir_label(controller, page)
        dir_text.tooltip = controller.source_dir or "Pick a directory"

    dir_pill = _state.get("dir_pill")
    if dir_pill is not None:
        dir_pill.tooltip = controller.source_dir or "Open directory"

    web_field = _state.get("web_dir_field")
    if web_field is not None:
        web_field.value = controller.source_dir or web_field.value

    theme_btn = _state.get("theme_btn")
    if theme_btn is not None:
        theme_btn.icon = _theme_icon(controller.settings.get("theme", "system"))

    _refresh_meta(controller)
    _refresh_thumbs(controller, page)
    page.update()


def _refresh_meta(controller):
    strip = _state.get("meta_strip")
    badges = _state.get("meta_badges")
    if strip is None or badges is None:
        return
    strip.visible = bool(controller.meta_shown)
    raw = controller.describe_current() or ""
    if not raw:
        badges.controls = [
            ft.Text("No image metadata", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        ]
        return
    parts = [p.strip() for p in raw.split("·") if p.strip()]
    if len(parts) <= 1:
        parts = [p.strip() for p in raw.split("|") if p.strip()]
    badges.controls = [
        ft.Container(
            content=ft.Text(part, size=11, selectable=True),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            border_radius=6,
            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
        )
        for part in parts
    ]


def _refresh_thumbs(controller, page):
    row = _state.get("thumb_row")
    if row is None:
        return
    controls = _thumb_controls(controller, page)
    row.controls = controls
    has_thumbs = len(controls) > 0
    for key in ("thumb_prev", "thumb_next"):
        btn = _state.get(key)
        if btn is not None:
            btn.disabled = not has_thumbs
    status = _state.get("thumb_status")
    if status is not None:
        if not controller.source_dir:
            status.value = "Queue empty"
        elif controller.finished():
            status.value = "Queue complete"
        elif not has_thumbs and controller.filter_text:
            status.value = f"No matches for '{controller.filter_text}'"
        else:
            status.value = f"{len(controls)} shown · {controller.remaining()} left"


def _dir_label(controller, page):
    if page.web:
        return "Server path"
    if not controller.source_dir:
        return "Open folder"
    return os.path.basename(controller.source_dir.rstrip(os.sep)) or controller.source_dir


def _theme_icon(theme_name: str):
    if theme_name == "light":
        return ft.Icons.LIGHT_MODE
    return ft.Icons.DARK_MODE


def _ensure_file_picker(page):
    # FilePicker is a Service in flet 1.x — it attaches to page.services,
    # NOT page.overlay (overlay would raise "Unknown control" at raise time).
    picker = _state.get("file_picker")
    if picker is None:
        picker = ft.FilePicker()
        _state["file_picker"] = picker
        page.services.append(picker)
        page.update()
    return picker


def _handle_open_dir(controller, page, path):
    try:
        controller.open_directory(path)
    except (OSError, ValueError) as exc:
        _snack(page, f"Error: {exc}")
        return
    _rebuild_chips(controller, page)
    _refresh(page, controller)


def _pick_dir_and_refresh(controller, page):
    async def _handler(_e):
        path = await _ensure_file_picker(page).get_directory_path(
            initial_directory=(
                controller.source_dir or controller.settings.get("last_dir") or None
            )
        )
        if path:
            _handle_open_dir(controller, page, path)

    return _handler


# -- header bar: menus (left), progress (center), folder + theme (right) ---


def build_app_bar(controller, page):
    counter = ft.Text(
        _counter_text(controller),
        size=13,
        weight=ft.FontWeight.W_600,
        text_align=ft.TextAlign.CENTER,
    )
    progress = ft.ProgressBar(
        value=_progress_value(controller),
        bar_height=4,
        border_radius=2,
        width=200,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
    )
    dir_text = ft.Text(
        _dir_label(controller, page),
        size=12,
        weight=ft.FontWeight.W_500,
        overflow=ft.TextOverflow.ELLIPSIS,
    )
    _state["counter"] = counter
    _state["progress"] = progress
    _state["dir_text"] = dir_text

    right_controls = []
    if page.web:
        field = ft.TextField(
            value=controller.source_dir or controller.settings.get("last_dir", ""),
            width=260,
            dense=True,
            hint_text="Directory path on server",
            tooltip="Directory path on the server machine",
        )

        def _open_web_dir(_e):
            _handle_open_dir(controller, page, field.value or "")

        _state["web_dir_field"] = field
        right_controls += [
            field,
            ft.FilledTonalButton("Open", on_click=_open_web_dir),
        ]
    else:
        dir_pill = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.FOLDER_OPEN, size=16),
                    dir_text,
                ],
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            border_radius=8,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            tooltip=controller.source_dir or "Open directory",
            on_click=_pick_dir_and_refresh(controller, page),
        )
        _state["dir_pill"] = dir_pill
        right_controls.append(dir_pill)

    right_controls.append(_theme_button(controller, page))

    center = ft.Column(
        [counter, progress],
        spacing=4,
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        tight=True,
    )

    return ft.Container(
        content=ft.Row(
            [
                build_menu_buttons(controller, page),
                ft.Container(content=center, expand=True, alignment=ft.Alignment.CENTER),
                ft.Row(
                    right_controls,
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        height=54,
        padding=ft.Padding.symmetric(horizontal=12),
        bgcolor=ft.Colors.SURFACE_CONTAINER,
        border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
    )


def _toggle_theme_action(controller, page):
    async def _toggle(_e):
        controller.settings["theme"] = (
            "light" if controller.settings.get("theme") == "dark" else "dark"
        )
        settings_mod.save_settings(controller.settings)
        page.theme_mode = _theme_mode(controller.settings["theme"])
        btn = _state.get("theme_btn")
        if btn is not None:
            btn.icon = _theme_icon(controller.settings["theme"])
        page.update()

    return _toggle


def _theme_button(controller, page):
    btn = ft.IconButton(
        icon=_theme_icon(controller.settings.get("theme", "system")),
        tooltip="Toggle dark/light theme",
        icon_size=20,
        on_click=_toggle_theme_action(controller, page),
    )
    _state["theme_btn"] = btn
    return btn


def _counter_mode_items(controller, page):
    mode_items: list[tuple[str, ft.PopupMenuItem]] = []
    for mode, label in (
        ("simple", "Counter: simple (x / y)"),
        ("extended", "Counter: per-category"),
        ("both", "Counter: both"),
    ):
        active = getattr(controller, "counter_mode", "simple") == mode
        item = ft.PopupMenuItem(
            content=ft.Text(label),
            checked=active,
        )

        def _set(_e, m=mode):
            controller.counter_mode = m
            for item_mode, menu_item in mode_items:
                menu_item.checked = item_mode == m
            counter = _state.get("counter")
            if counter is not None:
                counter.value = _counter_text(controller)
            page.update()

        item.on_click = _set
        mode_items.append((mode, item))
    return [item for _, item in mode_items]


def _about_dialog():
    def _open(_e):
        page = _state["page"]
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Image Categorizer"),
                content=ft.Text(
                    f"Gading's Image Categorizer v{__version__}\n\n"
                    "Fast keyboard triage for image classification datasets.\n"
                    "Built with Flet."
                ),
                actions=[
                    ft.TextButton("Close", on_click=lambda _e: page.pop_dialog())
                ],
            )
        )

    return _open


def _shortcuts_dialog():
    rows = [
        ("1–9", "Assign current image to category N"),
        ("s", "Skip image (leave in place)"),
        ("u", "Undo last move/copy"),
        ("r", "Rotate display 90° clockwise"),
        ("i", "Toggle metadata strip"),
        ("f", "Focus thumbnail filter"),
    ]

    def _open(_e):
        page = _state["page"]
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Keyboard Shortcuts"),
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Container(
                                    content=ft.Text(
                                        key,
                                        size=11,
                                        weight=ft.FontWeight.BOLD,
                                    ),
                                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
                                    border_radius=4,
                                    padding=ft.Padding.symmetric(
                                        horizontal=8, vertical=3
                                    ),
                                    width=46,
                                    alignment=ft.Alignment.CENTER,
                                ),
                                ft.Text(desc, size=13, expand=True),
                            ],
                            spacing=10,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        )
                        for key, desc in rows
                    ]
                    + [
                        ft.Container(height=6),
                        ft.Text(
                            "Note: click outside the Filter input to resume shortcuts.",
                            size=11,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                    tight=True,
                    spacing=8,
                    width=340,
                ),
                actions=[
                    ft.TextButton("Close", on_click=lambda _e: page.pop_dialog())
                ],
            )
        )

    return _open


def build_menu_buttons(controller, page):
    """Header dropdown menus: File / Edit / View / Help."""

    def _edit_categories(_e):
        page.show_dialog(_edit_categories_dialog(controller, page))

    def _meta_toggle(_e):
        controller.meta_shown = not controller.meta_shown
        _refresh(page, controller)

    def _popup(text, items, tooltip):
        return ft.PopupMenuButton(
            content=ft.Container(
                content=ft.Text(text, size=13, weight=ft.FontWeight.W_500),
                padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                border_radius=6,
            ),
            items=items,
            tooltip=tooltip,
        )

    return ft.Row(
        [
            _popup(
                "File",
                [
                    ft.PopupMenuItem(
                        content=ft.Text("Open directory..."),
                        icon=ft.Icons.FOLDER_OPEN,
                        on_click=_pick_dir_and_refresh(controller, page)
                        if not page.web
                        else (lambda _e: None),
                    ),
                    _exit_menu_item(page),
                ],
                "File",
            ),
            _popup(
                "Edit",
                [
                    ft.PopupMenuItem(
                        content=ft.Text("Edit categories..."),
                        icon=ft.Icons.EDIT,
                        on_click=_edit_categories,
                    ),
                ],
                "Edit",
            ),
            _popup(
                "View",
                [
                    *_counter_mode_items(controller, page),
                    ft.PopupMenuItem(
                        content=ft.Text("Show metadata (i)"),
                        icon=ft.Icons.INFO_OUTLINE,
                        on_click=_meta_toggle,
                    ),
                    _theme_menu_item(controller, page),
                ],
                "View",
            ),
            _popup(
                "Help",
                [
                    ft.PopupMenuItem(
                        content=ft.Text("Keyboard shortcuts..."),
                        icon=ft.Icons.KEYBOARD,
                        on_click=_shortcuts_dialog(),
                    ),
                    ft.PopupMenuItem(
                        content=ft.Text("About..."),
                        icon=ft.Icons.HELP_OUTLINE,
                        on_click=_about_dialog(),
                    ),
                ],
                "Help",
            ),
        ],
        spacing=2,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _exit_menu_item(page):
    async def _exit(_e):
        if not page.web and getattr(page, "window", None) is not None:
            try:
                await page.window.close()
            except RuntimeError:
                pass  # window may be unavailable in embedded/themeless runs

    return ft.PopupMenuItem(content=ft.Text("Exit"), on_click=_exit)


def _theme_menu_item(controller, page):
    return ft.PopupMenuItem(
        content=ft.Text("Toggle dark/light theme"),
        icon=ft.Icons.DARK_MODE,
        on_click=_toggle_theme_action(controller, page),
    )


# -- right sidebar: categories, actions, session, filter --------------------


def _section_header(title: str, trailing=None):
    children = [
        ft.Text(
            title.upper(),
            size=11,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.ON_SURFACE_VARIANT,
            expand=True,
        )
    ]
    if trailing is not None:
        children.append(trailing)
    return ft.Row(
        children,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=4,
    )


def _chip_controls(controller, page):
    controls = []
    for i, name in enumerate(controller.categories()):

        def _cat(_e, idx=i):
            try:
                controller.categorize(idx)
            except Exception as exc:  # noqa: BLE001 - surfaced by snack bar
                _snack(page, f"Error: {exc}")
            _refresh(page, controller)

        badge_label = str(i + 1) if i < 9 else "•"
        controls.append(
            ft.FilledTonalButton(
                content=ft.Row(
                    [
                        ft.Container(
                            content=ft.Text(
                                badge_label,
                                size=11,
                                weight=ft.FontWeight.BOLD,
                                color=ft.Colors.ON_PRIMARY,
                            ),
                            bgcolor=ft.Colors.PRIMARY,
                            border_radius=5,
                            width=22,
                            height=22,
                            alignment=ft.Alignment.CENTER,
                        ),
                        ft.Text(
                            name,
                            size=13,
                            weight=ft.FontWeight.W_500,
                            overflow=ft.TextOverflow.ELLIPSIS,
                            expand=True,
                        ),
                    ],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                key=f"cat_{i}",
                style=ft.ButtonStyle(
                    padding=ft.Padding.symmetric(horizontal=10, vertical=10),
                    shape=ft.RoundedRectangleBorder(radius=8),
                    alignment=ft.Alignment.CENTER_LEFT,
                ),
                on_click=_cat,
            )
        )
    return controls


def _rebuild_chips(controller, page):
    col = _state.get("chip_col")
    if col is not None:
        col.controls = _chip_controls(controller, page)
    if controller.source_dir:  # counts may have shifted on an edit
        _refresh(page, controller)


def _open_add_category_dialog(controller, page):
    field = ft.TextField(label="Category name", autofocus=True)

    def _confirm(_e):
        ok, msg = controller.add_category((field.value or "").strip())
        if not ok:
            field.error = msg
            field.update()
            return
        page.pop_dialog()
        _rebuild_chips(controller, page)
        _refresh(page, controller)

    def _clear_err(_e):
        if field.error:
            field.error = None
            field.update()

    field.on_change = _clear_err
    field.on_submit = _confirm

    dlg = ft.AlertDialog(
        title=ft.Text("Add category"),
        content=field,
        actions=[
            ft.TextButton("Cancel", on_click=lambda _e: page.pop_dialog()),
            ft.FilledButton("Add", on_click=_confirm),
        ],
    )
    page.show_dialog(dlg)


def build_chip_bar(controller, page):
    col = ft.Column(spacing=6, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    col.controls = _chip_controls(controller, page)
    _state["chip_col"] = col

    add_btn = ft.TextButton(
        "+ Add",
        icon=ft.Icons.ADD,
        on_click=lambda _e: _open_add_category_dialog(controller, page),
        style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=8, vertical=2)),
    )
    return ft.Column(
        [_section_header("Categories", add_btn), col],
        spacing=8,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def _edit_categories_dialog(controller, page):
    rows = []

    def _apply(_e):
        original = list(controller.categories())
        used = set()
        for entry, orig in rows:
            entry.error = None
            new = (entry.value or "").strip()
            if new == orig:
                used.add(orig)
                continue
            if new:
                ok, msg = controller.rename_category(orig, new)
                if not ok:
                    entry.error = msg
                    entry.update()
                    return
                used.add(new)
        # entries blanked by the user are deletions
        for orig in original:
            if orig not in used:
                ok, msg = controller.remove_category(orig)
                if not ok:
                    _snack(page, f"Error: {msg}")
                    return
        page.pop_dialog()
        _rebuild_chips(controller, page)
        _refresh(page, controller)

    for name in controller.categories():
        entry = ft.TextField(value=name, expand=True, dense=True)
        rows.append((entry, name))

    def _remove(entry):
        async def _del(_e):
            entry.value = ""
            entry.error = None
            entry.update()

        return _del

    content = ft.Column(
        [
            ft.Text(
                "Rename a category or clear its name to remove the button. "
                "Folders on disk are never deleted.",
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            ft.Column(
                [
                    ft.Row(
                        [
                            entry,
                            ft.IconButton(
                                ft.Icons.DELETE,
                                tooltip="Clear to remove",
                                on_click=_remove(entry),
                            ),
                        ],
                        spacing=4,
                    )
                    for entry, _ in rows
                ],
                spacing=8,
                scroll=ft.ScrollMode.AUTO,
            ),
        ],
        tight=True,
        spacing=12,
        width=360,
    )

    return ft.AlertDialog(
        title=ft.Text("Edit categories"),
        content=content,
        actions=[
            ft.TextButton("Cancel", on_click=lambda _e: page.pop_dialog()),
            ft.FilledButton("Save", on_click=_apply),
        ],
    )


def build_action_bar(controller, page):
    def _set_mode(e):
        selected = e.control.selected
        mode = "copy" if "copy" in selected else "move"
        controller.settings["mode"] = mode
        settings_mod.save_settings(controller.settings)
        page.update()

    def _set_subfolders(_e):
        controller.settings["subfolders"] = bool(sub_switch.value)
        settings_mod.save_settings(controller.settings)
        _snack(page, "Subfolders setting applies to the next directory open")

    def _skip(_e):
        controller.skip()
        _refresh(page, controller)

    def _undo(_e):
        _do_undo(controller, page)

    def _set_filter(e):
        controller.filter_text = e.data or ""
        _refresh(page, controller)

    current_mode = controller.settings.get("mode", "move")
    mode_seg = ft.SegmentedButton(
        selected={current_mode},
        allow_multiple_selection=False,
        allow_empty_selection=False,
        show_selected_icon=False,
        segments=[
            ft.Segment(
                value="move",
                label="Move",
                icon=ft.Icons.DRIVE_FILE_MOVE_OUTLINED,
            ),
            ft.Segment(
                value="copy",
                label="Copy",
                icon=ft.Icons.CONTENT_COPY,
            ),
        ],
        on_change=_set_mode,
    )
    sub_switch = ft.Switch(
        label="Include subfolders",
        value=bool(controller.settings.get("subfolders")),
        tooltip="Applies to the next directory open",
        on_change=_set_subfolders,
    )
    skip_btn = ft.FilledTonalButton(
        "Skip (s)",
        icon=ft.Icons.SKIP_NEXT,
        disabled=not controller.source_dir or controller.finished(),
        expand=True,
        on_click=_skip,
    )
    undo_btn = ft.OutlinedButton(
        "Undo (u)",
        icon=ft.Icons.UNDO,
        disabled=not controller.can_undo(),
        expand=True,
        on_click=_undo,
    )
    filter_field = ft.TextField(
        hint_text="Filter filename (f)",
        prefix_icon=ft.Icons.SEARCH,
        value=controller.filter_text,
        dense=True,
        on_change=_set_filter,
    )
    _state["skip_btn"] = skip_btn
    _state["undo"] = undo_btn
    _state["filter"] = filter_field

    return [
        ft.Divider(height=1),
        _section_header("Actions"),
        ft.Row([skip_btn, undo_btn], spacing=8),
        ft.Divider(height=1),
        _section_header("Session"),
        mode_seg,
        sub_switch,
        ft.Divider(height=1),
        _section_header("Filter"),
        filter_field,
        ft.Text(
            "Click outside after typing to resume 1–9/s/u/r/i/f shortcuts.",
            size=11,
            color=ft.Colors.ON_SURFACE_VARIANT,
        ),
    ]


def build_sidebar(controller, page):
    return ft.Container(
        content=ft.Column(
            [
                build_chip_bar(controller, page),
                *build_action_bar(controller, page),
            ],
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        width=SIDEBAR_WIDTH,
        padding=14,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border=ft.Border.only(left=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
    )


def build_top_bar(controller, page):
    """Compatibility wrapper returning the combined chip and action controls."""
    return build_sidebar(controller, page)


# -- thumbnail strip: prev / next buttons scroll the row --------------------


def build_thumb_strip(controller, page):
    row = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=8, expand=True)
    status = ft.Text(
        "Queue empty",
        size=11,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    prev_btn = ft.IconButton(
        ft.Icons.CHEVRON_LEFT,
        on_click=_thumb_scroll_back,
        tooltip="Scroll strip back",
        disabled=True,
    )
    next_btn = ft.IconButton(
        ft.Icons.CHEVRON_RIGHT,
        on_click=_thumb_scroll_forward,
        tooltip="Scroll strip forward",
        disabled=True,
    )
    _state["thumb_row"] = row
    _state["thumb_status"] = status
    _state["thumb_prev"] = prev_btn
    _state["thumb_next"] = next_btn
    _refresh_thumbs(controller, page)

    # flet awaits only handlers that are themselves coroutine functions
    # (base_control.py:516) — lambdas returning a coroutine never get awaited.
    return ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [prev_btn, row, next_btn],
                    spacing=4,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    expand=True,
                ),
                ft.Container(
                    content=status,
                    padding=ft.Padding.only(left=44, bottom=4),
                ),
            ],
            spacing=2,
            expand=True,
        ),
        height=116,
        padding=ft.Padding.only(left=6, right=6, top=8),
        bgcolor=ft.Colors.SURFACE_CONTAINER,
        border=ft.Border.only(top=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
    )


def _thumb_row():
    row = _state.get("thumb_row")
    if row is not None and row.controls:
        return row
    return None


async def _thumb_scroll_back(_e):
    row = _thumb_row()
    if row is not None:
        await row.scroll_to(delta=-360, duration=200)


async def _thumb_scroll_forward(_e):
    row = _thumb_row()
    if row is not None:
        await row.scroll_to(delta=360, duration=200)


def _thumb_controls(controller, page):
    current = controller.current_image()
    controls = []
    for path in controller.thumbnails(12):
        selected = path == current
        data = _thumb_bytes(path)
        if data is None:
            continue
        controls.append(
            ft.Container(
                content=ft.Image(
                    src=data,
                    fit=ft.BoxFit.CONTAIN,
                    border_radius=6,
                ),
                width=THUMB_SIZE,
                height=THUMB_SIZE,
                padding=3,
                border_radius=8,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
                border=ft.Border.all(2, ft.Colors.PRIMARY)
                if selected
                else ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                tooltip=os.path.basename(path),
                on_click=lambda e, p=path: _thumb_jump(controller, page, p),
            )
        )
    return controls


def _thumb_jump(controller, page, path):
    controller.jump_to(path)
    _refresh(page, controller)


@functools.lru_cache(maxsize=40)
def _thumb_bytes(path):
    try:
        with Image.open(path) as img:  # cached: full decode only once per path
            img.thumbnail((THUMB_SIZE, THUMB_SIZE))
            img.save(buf := io.BytesIO(), format="PNG")
    except Exception:  # noqa: BLE001 — display-safe: drop thumbnail, keep app running
        return None
    return buf.getvalue()


def build_meta_strip(controller, page):
    badges = ft.Row(wrap=True, spacing=6, run_spacing=6)
    strip = ft.Container(
        content=badges,
        visible=controller.meta_shown,
        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border=ft.Border.only(top=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
    )
    _state["meta_badges"] = badges
    _state["meta_strip"] = strip
    _refresh_meta(controller)
    return strip
