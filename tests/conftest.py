from pathlib import Path

import pytest

from blindspot import db
from blindspot.config import load_settings

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cfg(tmp_path):
    s = load_settings(ROOT / "config.yaml", root=tmp_path)
    return s


@pytest.fixture
def con():
    c = db.connect(":memory:")
    yield c
    c.close()
