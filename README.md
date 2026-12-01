# GrünstromIndex for Home Assistant

A Home Assistant integration for the [GrünstromIndex](https://corrently.io/books/grunstromindex)
by STROMDAO.

Forecasts, hour by hour and about three days ahead,
how much green power the grid carries, for a german postcode (PLZ).

Use it to run flexible loads, such as charging an
electric car, in the greenest hours.

## Installation

### Home Assistant Marketplace (HACS)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Marrrrtthias&repository=ha-gruenstromindex&category=integration)

The button opens this repository in the Marketplace of your Home Assistant (in HACS before
2026.11). Install **GrünstromIndex** there and restart Home Assistant. Or add it by hand:

1. Open **Settings** > **Marketplace** and choose **Add from link**.
2. Enter `https://github.com/Marrrrtthias/ha-gruenstromindex`, category **Integration**.
3. Install **GrünstromIndex** and restart Home Assistant.

### Manual

Copy `custom_components/gruenstromindex` into the `custom_components` folder of your
Home Assistant configuration and restart Home Assistant.

## Configuration

[![Open your Home Assistant instance and start setting up GrünstromIndex.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=gruenstromindex)

Or open **Settings** > **Devices & services** > **Add integration** > **GrünstromIndex**.

| Field | Description |
|-------|-------------|
| Postcode | German postcode with five digits. |
| Token (optional) | A free token from [console.corrently.io](https://console.corrently.io/). Recommended: the provider has announced it will phase out requests without a token. The setup dialog links there too. |

Postcode and token can be changed later with **Reconfigure**. Each postcode is its own entry.

The integration requests the forecast once an hour. If a request fails, it keeps the previous
forecast for as long as that still covers the current hour.

## Entities

| Entity | Description |
|--------|-------------|
| GrünstromIndex | Index of the current hour, 0 (little green power) to 100 (much green power). The attribute `forecast` lists the current and all upcoming hours with `start`, `end`, `gsi`, `co2_g_standard` and `co2_g_oekostrom`; it is not stored in the recorder database. |
| CO2 standard power | CO2 emissions of standard grid power in the current hour, in gCO2eq/kWh. |
| CO2 green power tariff | CO2 emissions of a green power tariff in the current hour. Disabled by default. |
| Greenest hour | Start of the greenest hour within the next 24 hours. When the current hour is the greenest, this is the start of the current hour, so it can lie up to an hour in the past. |

## Action `gruenstromindex.get_best_hours`

Returns the greenest hours to run a load that needs a given duration. It answers from the
forecast already fetched, so automations can call it as often as they like without causing
API requests. The full forecast is available in the `forecast` attribute of the
GrünstromIndex sensor.

| Field | Description |
|-------|-------------|
| `duration` | Required. How long the load needs to run. |
| `horizon` | How far ahead to look, 1 to 96 hours. Default: 24 hours. |
| `config_entry` | The postcode entry. Can be left out when only one is configured. |

Candidates are the current hour and every hour that starts within the horizon. Hours are
taken from the highest index down until the time left in them covers `duration`; the current
hour only counts with the time remaining in it. The hours need not be consecutive. On a tie
the earlier hour wins. A duration of zero selects no hours.

Response for a duration of 90 minutes:

```yaml
zip_code: "67655"
now_in_window: false     # true if the current hour is one of the best hours
start: "2026-12-02T11:00:00+00:00"
average_gsi: 86.5
hours:
  - start: "2026-12-02T11:00:00+00:00"
    end: "2026-12-02T12:00:00+00:00"
    gsi: 86.5
    co2_g_standard: 72
    co2_g_oekostrom: 13
  - start: "2026-12-02T12:00:00+00:00"
    # ...
```

### Example: charge the car in the greenest hours

```yaml
- variables:
    charge_minutes: "{{ states('sensor.car_estimated_charge_duration') }}"
# Without an estimate, charge right away instead of waiting for a window.
- if:
    - "{{ not is_number(charge_minutes) }}"
  then:
    - action: switch.turn_on
      target:
        entity_id: switch.wallbox
    - stop: "No charging time estimate"
- action: gruenstromindex.get_best_hours
  data:
    duration:
      minutes: "{{ charge_minutes | int }}"
    horizon:
      hours: 12
  response_variable: gsi
- if:
    - "{{ gsi.now_in_window }}"
  then:
    - action: switch.turn_on
      target:
        entity_id: switch.wallbox
  else:
    - action: switch.turn_off
      target:
        entity_id: switch.wallbox
```

## Data and licence

Forecast data is provided by STROMDAO GmbH under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) and its
[fair use policy](https://corrently.io/books/stromdao-gmbh/page/fair-use-policy): free for
non-commercial use.

The code of this integration is licensed under the MIT licence.

## Development

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest --cov
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

The tests never call the API. They run against recorded responses in `tests/fixtures`:
postcode 67655 for nearly all tests, with time frozen inside that forecast, and 71254 for
switching an entry to another postcode. The test plugin blocks network sockets. To record
fresh responses, run `python scripts/record_fixtures.py 67655 71254`, then update the
expected values in the tests.
