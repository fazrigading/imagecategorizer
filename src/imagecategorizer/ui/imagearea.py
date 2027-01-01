import math
import os

import flet as ft

# Single session only (desktop / one web client)
_state = {
    "image": None,          # ft.Image | None
    "container": None,      # ft.Container | None
    "detector": None,       # ft.GestureDetector | None
    "empty_view": None,     # ft.Container | None
    "finished_view": None,  # ft.Container | None
    "finished_stats": None, # ft.Row | None
    "finished_undo": None,  # ft.OutlinedButton | None
    "filename_text": None,  # ft.Text | None
    "zoom_btn": None,       # ft.TextButton | None
    "info_btn": None,       # ft.IconButton | None
    "scale": 1.0,
    "off": (0.0, 0.0),
    "path": None,
    "rot": 0,  # degrees, clockwise
}
MIN_SCALE, MAX_SCALE = 0.1, 20.0
CANVAS_BG = "#121417"


def build_image_area(
    controller,
    on_open_dir=None,
    on_undo=None,
    on_toggle_info=None,
):
    image = ft.Image(
        src=b"",
        expand=True,
        fit=ft.BoxFit.CONTAIN,
        border_radius=8,
        visible=False,
    )
    detector = ft.GestureDetector(
        content=image,
        drag_interval=10,
        on_scroll=_on_scroll,
        on_scale_update=_on_scale_update,
        on_pan_update=_on_pan_update,
        expand=True,
    )
    container = ft.Container(
        content=detector,
        expand=True,
        alignment=ft.Alignment.CENTER,
        padding=12,
    )

    empty_view = _build_empty_view(on_open_dir)
    finished_view, finished_stats, finished_undo = _build_finished_view(
        on_open_dir, on_undo
    )

    stage = ft.Container(
        content=ft.Stack(
            [
                container,
                empty_view,
                finished_view,
            ],
            expand=True,
        ),
        bgcolor=CANVAS_BG,
        expand=True,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
    )

    toolbar = _build_stage_toolbar(on_toggle_info)

    _state["image"] = image
    _state["container"] = container
    _state["detector"] = detector
    _state["empty_view"] = empty_view
    _state["finished_view"] = finished_view
    _state["finished_stats"] = finished_stats
    _state["finished_undo"] = finished_undo

    refresh(controller)

    return ft.Column([stage, toolbar], spacing=0, expand=True)


def _build_empty_view(on_open_dir):
    return ft.Container(
        content=ft.Column(
            [
                ft.Icon(
                    ft.Icons.IMAGE_OUTLINED,
                    size=56,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                ft.Text(
                    "No folder open",
                    size=20,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.WHITE,
                ),
                ft.Text(
                    "Open a directory to start triaging images with your keyboard.",
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Container(height=8),
                ft.FilledButton(
                    "Open directory",
                    icon=ft.Icons.FOLDER_OPEN,
                    on_click=on_open_dir,
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
            tight=True,
        ),
        alignment=ft.Alignment.CENTER,
        expand=True,
        padding=24,
        visible=True,
    )


def _build_finished_view(on_open_dir, on_undo):
    stats = ft.Row(
        wrap=True,
        spacing=8,
        run_spacing=8,
        alignment=ft.MainAxisAlignment.CENTER,
    )
    undo_btn = ft.OutlinedButton(
        "Undo last (u)",
        icon=ft.Icons.UNDO,
        on_click=on_undo,
        visible=False,
    )
    view = ft.Container(
        content=ft.Column(
            [
                ft.Icon(
                    ft.Icons.CHECK_CIRCLE_OUTLINE,
                    size=56,
                    color=ft.Colors.GREEN_400,
                ),
                ft.Text(
                    "All images triaged",
                    size=20,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.WHITE,
                ),
                ft.Container(content=stats, padding=ft.Padding.symmetric(vertical=6)),
                ft.Row(
                    [
                        undo_btn,
                        ft.FilledButton(
                            "Open another folder",
                            icon=ft.Icons.FOLDER_OPEN,
                            on_click=on_open_dir,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=12,
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10,
            tight=True,
        ),
        alignment=ft.Alignment.CENTER,
        expand=True,
        padding=24,
        visible=False,
    )
    return view, stats, undo_btn


def _build_stage_toolbar(on_toggle_info):
    filename_text = ft.Text(
        "No image selected",
        size=12,
        color=ft.Colors.ON_SURFACE_VARIANT,
        overflow=ft.TextOverflow.ELLIPSIS,
        expand=True,
    )
    zoom_btn = ft.TextButton(
        "100%",
        tooltip="Reset zoom and pan",
        on_click=lambda _e: reset_view(),
    )
    info_btn = ft.IconButton(
        icon=ft.Icons.INFO_OUTLINE,
        tooltip="Toggle metadata (i)",
        icon_size=18,
        on_click=on_toggle_info,
    )
    _state["filename_text"] = filename_text
    _state["zoom_btn"] = zoom_btn
    _state["info_btn"] = info_btn

    return ft.Container(
        content=ft.Row(
            [
                filename_text,
                ft.Row(
                    [
                        ft.IconButton(
                            icon=ft.Icons.ZOOM_OUT,
                            tooltip="Zoom out",
                            icon_size=18,
                            on_click=lambda _e: zoom_by(0.8),
                        ),
                        zoom_btn,
                        ft.IconButton(
                            icon=ft.Icons.ZOOM_IN,
                            tooltip="Zoom in",
                            icon_size=18,
                            on_click=lambda _e: zoom_by(1.25),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.ROTATE_RIGHT,
                            tooltip="Rotate 90° clockwise (r)",
                            icon_size=18,
                            on_click=lambda _e: rotate_current(),
                        ),
                        info_btn,
                    ],
                    spacing=2,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        height=40,
        padding=ft.Padding.symmetric(horizontal=12),
        bgcolor=ft.Colors.SURFACE_CONTAINER,
        border=ft.Border.only(top=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
    )


def refresh(controller):
    img = controller.current_image()
    has_dir = bool(controller.source_dir)
    is_finished = has_dir and controller.finished()

    empty_view = _state["empty_view"]
    finished_view = _state["finished_view"]
    container = _state["container"]
    image = _state["image"]

    if image is None:
        return

    if empty_view is not None:
        empty_view.visible = not has_dir
    if finished_view is not None:
        finished_view.visible = is_finished
        if is_finished:
            _update_finished_summary(controller)
    if container is not None:
        container.visible = has_dir and not is_finished

    if img != _state["path"]:
        _state["path"] = img
        _state["scale"] = 1.0
        _state["off"] = (0.0, 0.0)
        _state["rot"] = 0
        data = _to_src(img) if img is not None else None
        if data is None:
            image.visible = False
        else:
            image.src = data
            image.visible = True

    filename_text = _state["filename_text"]
    if filename_text is not None:
        if img:
            filename_text.value = os.path.basename(img)
            filename_text.tooltip = img
        elif is_finished:
            filename_text.value = "Done"
            filename_text.tooltip = ""
        else:
            filename_text.value = "No image selected"
            filename_text.tooltip = ""

    info_btn = _state["info_btn"]
    if info_btn is not None:
        info_btn.icon = ft.Icons.INFO if controller.meta_shown else ft.Icons.INFO_OUTLINE

    _apply()


def _update_finished_summary(controller):
    stats = _state["finished_stats"]
    undo_btn = _state["finished_undo"]
    if stats is not None:
        counts, skipped = controller.count_categories()
        chips = [
            _stat_pill(f"{name}: {counts.get(name, 0)}")
            for name in controller.categories()
        ]
        if skipped:
            chips.append(_stat_pill(f"Skipped: {skipped}"))
        stats.controls = chips
    if undo_btn is not None:
        undo_btn.visible = controller.can_undo()


def _stat_pill(label: str):
    return ft.Container(
        content=ft.Text(label, size=12, color=ft.Colors.WHITE),
        bgcolor=ft.Colors.GREY_800,
        border_radius=16,
        padding=ft.Padding.symmetric(horizontal=12, vertical=6),
    )


def rotate_current():
    # Spec: rotate resets zoom and re-fits
    _state["scale"] = 1.0
    _state["off"] = (0.0, 0.0)
    _state["rot"] = (_state["rot"] + 90) % 360
    _apply()


def reset_view():
    _state["scale"] = 1.0
    _state["off"] = (0.0, 0.0)
    _apply()


def zoom_by(factor: float):
    old = _state["scale"]
    _state["scale"] = min(max(old * factor, MIN_SCALE), MAX_SCALE)
    _apply()


def _to_src(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None  # silent-safe: show empty frame rather than crash


def _apply():
    image, container = _state["image"], _state["container"]
    if image is None:
        return
    image.scale = _state["scale"]
    image.rotate = ft.Rotate(
        round(math.radians(_state["rot"]), 4), alignment=ft.Alignment.CENTER
    )
    if container is not None:
        container.offset = ft.Offset(*_state["off"])
    zoom_btn = _state["zoom_btn"]
    if zoom_btn is not None:
        zoom_btn.content = f"{round(_state['scale'] * 100)}%"
        _sync(zoom_btn)
    _sync(image)
    _sync(container)
    _sync(_state["filename_text"])
    _sync(_state["info_btn"])


def _sync(ctrl):
    if ctrl is None:
        return
    try:
        ctrl.update()
    except RuntimeError:
        pass  # Control must be added to the page first — not attached yet


def _on_scroll(e):
    # Flutter semantics: scroll_delta.y > 0 is a wheel-down tick, y < 0 is
    # wheel-up. Wheel-up zooms in (standard viewer convention).
    zoom_in = e.scroll_delta.y < 0
    zoom_by(1.25 if zoom_in else 0.8)


def _on_scale_update(e):
    zoom_by(e.scale)


def _on_pan_update(e):
    d = e.local_delta
    if d is None:
        return
    off = _state["off"]
    # No clamping: position resets on next image, so pan can't lose the image.
    _state["off"] = (off[0] + d.x, off[1] + d.y)
    if _state["container"]:
        _state["container"].offset = ft.Offset(*_state["off"])
        _sync(_state["container"])
