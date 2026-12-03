import json
from pathlib import Path
from typing import Any

FIXTURES_DIR = Path(__file__).parent


def load_json(relative_path: str) -> Any:
    """Load a recorded provider response, e.g. `load_json("open_meteo/forecast.json")`."""
    return json.loads((FIXTURES_DIR / relative_path).read_text(encoding="utf-8"))
