# Changelog

## 0.2.3

- The password field is masked in the setup, re-authentication and reconfigure forms.

## 0.2.2

- Brand logo resized to 384x256 (`logo.png`) and 768x512 (`logo@2x.png`), as required by
  Home Assistant and HACS.

## 0.2.1

- Brand icon at 256x256 (`icon.png`) and 512x512 (`icon@2x.png`), as required by
  Home Assistant and HACS.

## 0.2.0

Requires pypurelinkmatrix 0.1.3 and Home Assistant 2025.3 or newer.

### Fixed

- Port and preset names no longer jump back to the defaults (`Input_1`, `Preset_1`...) and
  the routing no longer shows every output on input 1 after a failed poll: the entities
  keep the last real values or become unavailable.
- Names were shifted by one port (input 1 showed input 2's name).
- Entity names follow the names on the matrix: the entry reloads when they change.

### Added

- Works with a matrix that is switched off most of the time: setup no longer fails, and
  while the device is off only a TCP check runs every 60 seconds (no HTTP requests).
- Requests to the matrix are serialized and time out after 15 seconds.
- Re-authentication when the password changes, and **Reconfigure** to change address or
  credentials.
- The matrix is identified by its MAC address: adding it again at a new address updates the
  existing entry. Existing entries are migrated automatically.
- Diagnostics download (credentials, addresses and MAC are redacted).
- Italian translation; translated entity names and error messages.
- Automated tests, ruff and hassfest/HACS checks in CI.

### Changed

- Preset buttons no longer force their entity ID to `button.purelink_preset_N`. Existing
  entities keep their IDs.
