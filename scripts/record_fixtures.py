"""Record the API responses the tests run against.

Run manually when the API format changes; the tests themselves never call the API:

    python scripts/record_fixtures.py 67655 71254

Each postcode is stored as tests/fixtures/prediction_<postcode>.json. The tests
freeze time inside the recorded forecast for 67655 and assert values from it,
so re-recording that one means updating the expected values (and NOW in
tests/conftest.py).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import urllib.request

API_URL = "https://api.corrently.io/v2.0/gsi/prediction"
FIXTURES = Path(__file__).parent.parent / "tests" / "fixtures"


def record(zip_code: str) -> None:
    """Fetch the forecast for one postcode and store it."""
    # The API's CDN refuses urllib's default user agent.
    request = urllib.request.Request(
        f"{API_URL}?zip={zip_code}",
        headers={"User-Agent": "ha-gruenstromindex-fixture-recorder"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if not payload.get("forecast"):
        raise SystemExit(f"No forecast for {zip_code}: {payload}")
    target = FIXTURES / f"prediction_{zip_code}.json"
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(payload['forecast'])} hours to {target}")


def main() -> None:
    """Record every postcode given on the command line."""
    zip_codes = sys.argv[1:]
    if not zip_codes:
        raise SystemExit(__doc__)
    for zip_code in zip_codes:
        record(zip_code)


if __name__ == "__main__":
    main()
