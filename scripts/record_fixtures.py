"""Record the API response the tests run against.

Run manually when the API format changes; the tests themselves never call the API:

    python scripts/record_fixtures.py

The tests freeze time inside the recorded forecast and assert values from it, so
re-recording means updating the expected values (and NOW in tests/conftest.py).
"""

from __future__ import annotations

import json
from pathlib import Path
import urllib.request

API_URL = "https://api.corrently.io/v2.0/gsi/prediction"
ZIP_CODE = "67655"
FIXTURE = Path(__file__).parent.parent / "tests" / "fixtures" / "prediction_67655.json"


def main() -> None:
    """Fetch the forecast for the test postcode and store it."""
    with urllib.request.urlopen(f"{API_URL}?zip={ZIP_CODE}", timeout=30) as response:
        payload = json.load(response)
    if not payload.get("forecast"):
        raise SystemExit(f"No forecast in the response: {payload}")
    FIXTURE.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(payload['forecast'])} hours to {FIXTURE}")


if __name__ == "__main__":
    main()
