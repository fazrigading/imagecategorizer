import tempfile
from pathlib import Path

from PIL import Image


def test_ui_imports():
    from imagecategorizer.ui import app, imagearea
    for fn in (
        app.build_app_bar,
        app.build_chip_bar,
        app.build_action_bar,
        app.build_sidebar,
        imagearea.build_image_area,
    ):
        assert callable(fn)


def test_controller_hot_path_ui_free():
    src = Path("src/imagecategorizer/controller.py").read_text()
    assert "import flet" not in src, "controller must stay framework-free"


def test_ui_states_and_msgpack_serialization():
    import flet as ft
    import msgpack
    from flet.messaging.protocol import configure_encode_object_for_msgpack

    from imagecategorizer.ui import app, imagearea

    class FakePage:
        title = ""
        padding = 0
        spacing = 0
        theme = None
        dark_theme = None
        theme_mode = None
        web = False
        on_keyboard_event = None

        def __init__(self):
            self.services = []
            self.controls = []

        def add(self, *c):
            self.controls.extend(c)

        def update(self):
            pass

        def show_dialog(self, d):
            pass

    page = FakePage()
    app.main_page(page)

    assert len(page.controls) == 1
    assert imagearea._state["empty_view"].visible is True
    assert imagearea._state["finished_view"].visible is False
    assert imagearea._state["image"].visible is False
    assert imagearea._state["image"].src == b""

    enc = configure_encode_object_for_msgpack(ft.BaseControl)
    msgpack.packb(page.controls[0], default=enc)

    with tempfile.TemporaryDirectory() as td:
        good = Path(td) / "a.png"
        bad = Path(td) / "b.png"
        Image.new("RGB", (16, 16), "red").save(good)
        bad.write_bytes(b"not-an-image")

        controller = app._state["controller"]
        controller.source_dir = td
        controller.model.images = [str(good), str(bad)]
        controller.model.cursor = 0
        app._refresh(page, controller)

        assert imagearea._state["empty_view"].visible is False
        assert imagearea._state["finished_view"].visible is False
        assert imagearea._state["image"].visible is True
        assert isinstance(imagearea._state["image"].src, bytes)

        thumbs = app._state["thumb_row"].controls
        assert len(thumbs) == 1
        assert isinstance(thumbs[0].border, ft.Border)
        msgpack.packb(page.controls[0], default=enc)

        # Finished state
        controller.model.cursor = 2
        app._refresh(page, controller)
        assert imagearea._state["finished_view"].visible is True
        assert imagearea._state["image"].visible is False
        msgpack.packb(page.controls[0], default=enc)
