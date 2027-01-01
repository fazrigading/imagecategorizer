import imagecategorizer


def test_package_exports_version():
    assert imagecategorizer.__version__ == "1.0.0"


def test_app_module_exposes_main():
    from imagecategorizer.__main__ import main

    assert callable(main)
