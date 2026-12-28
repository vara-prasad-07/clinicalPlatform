from backend.scenarios import write_examples
import pytest
from backend.pipeline import build


@pytest.fixture
def source(tmp_path):
    write_examples(tmp_path)
    return tmp_path


@pytest.fixture
def db(source):
    target = source / "store.duckdb"
    build(source, target)
    return target
