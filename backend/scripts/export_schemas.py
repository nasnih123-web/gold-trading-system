"""Export Pydantic contracts to shared/schemas/*.json (single source of truth for the frontend)."""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app.schemas.contracts import ALL_CONTRACTS  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / "shared" / "schemas"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, model in ALL_CONTRACTS.items():
        (OUT / f"{name}.schema.json").write_text(json.dumps(model.model_json_schema(), indent=2), "utf-8")
    print(f"exported {len(ALL_CONTRACTS)} schemas to {OUT}")


if __name__ == "__main__":
    main()
