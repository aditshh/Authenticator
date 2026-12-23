import os

import pytest

# Keep tests off the real screen and the real clipboard.
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="session")
def app():
    yield QApplication.instance() or QApplication([])
