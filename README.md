# GrünstromIndex for Home Assistant

A Home Assistant integration for the [GrünstromIndex](https://corrently.io/books/grunstromindex)
by STROMDAO. For a German postcode it forecasts, hour by hour and about three days ahead,
how much green power the grid carries. Use it to run flexible loads, such as charging an
electric car, in the greenest hours instead of whenever power happens to be greener than
average.

## Installation

### Home Assistant Marketplace (HACS)

1. Open **Settings** > **Marketplace** and choose **Add from link**.
2. Enter `https://github.com/Marrrrtthias/ha-gruenstromindex`, category **Integration**.
3. Install **GrünstromIndex** and restart Home Assistant.

### Manual

Copy `custom_components/gruenstromindex` into the `custom_components` folder of your
Home Assistant configuration and restart Home Assistant.

## Configuration

**Settings** > **Devices & services** > **Add integration** > **GrünstromIndex**.

| Field | Description |
|-------|-------------|
| Postcode | German postcode with five digits. |
| Token (optional) | A free token from [console.corrently.io](https://console.corrently.io/). Recommended: the provider is phasing out requests without a token. The setup dialog links there too. |

Postcode and token can be changed later with **Reconfigure**. Each postcode is its own entry.

The integration requests the forecast once an hour. If a request fails, it keeps the previous
forecast for as long as that still covers the current hour.

## Entities

| Entity | Description |
|--------|-------------|
| GrünstromIndex | Index of the current hour, 0 (little green power) to 100 (much green power). The attribute `forecast` lists the upcoming hours; it is not stored in the recorder database. |
| CO2 standard power | CO2 emissions of standard grid power in the current hour, in gCO2eq/kWh. |
| CO2 green power tariff | CO2 emissions of a green power tariff in the current hour. Disabled by default. |
| Greenest hour | Start of the greenest hour within the next 24 hours. |

## Action `gruenstromindex.get_best_hours`

Returns the greenest hours to run a load that needs a given duration. It answers from the
forecast already fetched, so automations can call it as often as they like without causing
API requests. The full forecast is available in the `forecast` attribute of the
GrünstromIndex sensor.

| Field | Description |
|-------|-------------|
| `duration` | Required. How long the load needs to run. Rounded up to whole hours. |
| `horizon` | How far ahead to look, 1 to 96 hours. Default: 24 hours. |
| `config_entry` | The postcode entry. Can be left out when only one is configured. |

The best hours are the `duration` hours with the highest index that start within the
horizon, counting the current hour. They need not be consecutive. On a tie the earlier hour
wins. The current hour counts as a full hour even when part of it has passed.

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
- action: gruenstromindex.get_best_hours
  data:
    duration:
      minutes: "{{ states('sensor.car_estimated_charge_duration') | int(0) }}"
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

The tests never call the API. They run against a recorded response for postcode 67655 in
`tests/fixtures`, with time frozen inside that forecast, and the test plugin blocks network
sockets. To record a fresh response, run `python scripts/record_fixtures.py`, then update the
expected values in the tests.
