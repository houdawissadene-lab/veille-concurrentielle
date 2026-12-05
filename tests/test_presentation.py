from streamlit.testing.v1 import AppTest


def test_app_starts():
    app = AppTest.from_file("../src/presentation/app.py").run(timeout=30)
    assert not app.exception
