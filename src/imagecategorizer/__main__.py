import os
import sys


def main():
    from imagecategorizer.ui.app import main_page

    web = "--web" in sys.argv[1:]
    if not web and sys.platform == "linux":
        os.environ.setdefault("FLET_NO_IMPELLER", "true")
    import flet as ft

    ft.run(
        main_page,
        view=ft.AppView.WEB_BROWSER if web else ft.AppView.FLET_APP,
    )


if __name__ == "__main__":
    main()
