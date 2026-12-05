# PureLink Matrix for Home Assistant

Control a PureLink HDMI matrix switcher from Home Assistant: choose which input goes to each
output and recall the presets stored in the matrix.

It talks to the matrix's own web interface over the local network, using the
[pypurelinkmatrix](https://github.com/MatteoGheza/pypurelinkmatrix) library. No cloud, no
extra hardware.

Tested with the **PureTools PT-MA-HD44M** (4x4 4K HDMI matrix).

## Installation

### HACS

1. In HACS, open the menu in the top right corner and choose **Custom repositories**.
2. Add `https://github.com/MatteoGheza/homeassistant_purelink_matrix` with type
   **Integration**.
3. Search for **PureLink Matrix**, download it and restart Home Assistant.

### Manual

Copy `custom_components/purelink_matrix` into the `custom_components` folder of your Home
Assistant configuration and restart Home Assistant.

## Configuration

Go to **Settings → Devices & services → Add integration** and search for **PureLink Matrix**.
The matrix must be switched on while you add it.

| Field    | Description                                                              |
|----------|--------------------------------------------------------------------------|
| Host     | IP address or hostname of the matrix (the one you open in the browser)  |
| Port     | Port of the web page, normally 80                                        |
| Username | Login of the matrix web page, `admin` by default                         |
| Password | Password of the matrix web page, `admin` by default                      |

The matrix only accepts usernames and passwords of 1 to 15 letters, digits or underscores.

If the matrix gets a new IP address, use **Reconfigure** on the integration entry. If you
add it again at the new address, the existing entry is updated (the matrix is recognised by
its MAC address). If the password changes, Home Assistant asks you to log in again.

## Entities

Names come from the matrix: rename inputs, outputs and presets on its web page and the
entities follow (the integration reloads itself when it notices the change).

| Entity | What it does |
|---|---|
| **⟨output⟩ source** (select, one per output) | Shows and changes the input routed to that output. Options look like `Input 2 (Camera)` |
| **Recall ⟨preset⟩** (button, one per preset) | Recalls one of the 8 presets saved in the matrix |

Example: send input 3 to two outputs from an automation or script (check the entity IDs on
the device page, they include the matrix's name).

```yaml
actions:
  - action: select.select_option
    target:
      entity_id:
        - select.purelink_matrix_192_168_1_50_projector_source
        - select.purelink_matrix_192_168_1_50_tv_source
    data:
      option: "Input 3 (PC)"
```

Option labels contain the input name, so if you rename an input, update the automations that
use it. Preset buttons are simpler: `button.press` doesn't take any option.

## How it works with a matrix that is often off

Matrices like this are often switched on only for events. The integration is built for that:

- Home Assistant starts normally even if the matrix is off. Its entities are just
  *unavailable*.
- While the matrix is off, Home Assistant only checks every **60 seconds** whether its web
  port answers (a TCP connection, no HTTP requests, no login).
- When it answers, Home Assistant logs in and reads the state. Then it polls every
  **30 seconds** with one small request: the matrix only sends back what changed.
- Requests are never sent in parallel and time out after 15 seconds. The matrix is a small
  embedded device and handles concurrent requests badly.
- Going offline and coming back are logged once, not at every check.

## Known limitations

- Only the PT-MA-HD44M (4 inputs, 4 outputs, 8 presets) has been tested.
- Audio on/off per output and EDID settings are supported by the library but not exposed as
  entities yet: they have not been checked on a real device.
- Saving presets and renaming ports must be done on the matrix's web page.
- The matrix's web interface uses plain HTTP and only base64-encodes the password. Keep it on
  a network you trust.

## Troubleshooting

To enable debug logging, add this to `configuration.yaml` and restart:

```yaml
logger:
  logs:
    custom_components.purelink_matrix: debug
    pypurelinkmatrix: debug
```

When opening an issue, attach the logs and the diagnostics file (on the integration's
device page, **⋮ → Download diagnostics**). Passwords, addresses and the MAC address are
removed from it.

## Removal

1. **Settings → Devices & services → PureLink Matrix → ⋮ → Delete**.
2. If you installed it with HACS, remove it from HACS too, then restart Home Assistant.

## Development

The [devcontainer](.devcontainer.json) installs everything; `scripts/develop` starts Home
Assistant with the integration loaded. Without hardware, use the simulator that comes with
the library (`pip install "pypurelinkmatrix[simulator]"`, then `purelink-sim`) and add it as
host `127.0.0.1`, port `8000`.

```bash
pip install -r requirements_test.txt
pytest
scripts/lint
```

## Notes

- AI was used to help convert the original library into this Home Assistant custom component.
- Testing and validation were performed manually.
- Tested only with `PureTools PT-MA-HD44M 4x4 4K HDMI Matrix`.

This project is not affiliated with or endorsed by PureLink.

## Thanks

Huge thanks to [integration_blueprint](https://github.com/ludeeus/integration_blueprint) by ludeeus.
