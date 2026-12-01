import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import Config          # noqa: E402
from src.database import Database     # noqa: E402


@pytest.fixture
def cfg(tmp_path):
    return Config(db_path=tmp_path / "t.db", log_dir=tmp_path / "logs", report_dir=tmp_path / "reports",
                  backup_dir=tmp_path / "bk", cities=["Mumbai,IN", "Delhi,IN", "Guntur,IN"],
                  demo=True, request_delay_s=0)


@pytest.fixture
def db(cfg):
    d = Database(cfg.db_path)
    d.init_schema()
    return d
