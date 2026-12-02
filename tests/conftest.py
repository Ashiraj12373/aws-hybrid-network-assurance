import copy
import json
from pathlib import Path
import pytest


@pytest.fixture

def design():
    path = Path(__file__).parents[1] / "config" / "topology.json"
    return copy.deepcopy(json.loads(path.read_text(encoding="utf-8")))
