from ytstudio import TEMPLATES


def test_package_imports():
    assert TEMPLATES.name == "templates"
