import pytest

from src.config import Settings
from src.processing import Pipeline


@pytest.fixture
def pipe(tmp_path):
    p = Pipeline(Settings("simulation", "test", tmp_path / "cache"), tmp_path / "test.db")
    p.batch()
    yield p
    p.store.close()
