import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from acme_crm import db


@pytest.fixture
def tmp_db(tmp_path):
    path = tmp_path / "test_crm.db"
    db.reset(path)
    conn = db.connect(path)
    yield conn
    conn.close()
