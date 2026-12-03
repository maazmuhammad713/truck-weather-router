from pathlib import Path

from django.core.management import call_command

COMMITTED_SCHEMA = Path(__file__).resolve().parents[3] / "openapi.yaml"


def test_committed_schema_matches_the_code(tmp_path: Path) -> None:
    generated = tmp_path / "openapi.yaml"

    call_command("spectacular", "--validate", "--fail-on-warn", "--file", str(generated))

    assert generated.read_text(encoding="utf-8") == COMMITTED_SCHEMA.read_text(encoding="utf-8"), (
        "openapi.yaml is stale: run `python manage.py spectacular --file openapi.yaml`."
    )
