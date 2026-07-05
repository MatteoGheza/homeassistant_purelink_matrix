"""Constants for the PureLink Matrix integration."""

DOMAIN = "purelink_matrix"

DEFAULT_PORT = 80
DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "admin"

# EDID profile names for select entities.
# Keys match the 0-based index returned by the status binary parser.
EDID_PROFILES: dict[int, str] = {
    0: "Default1: 4K60 444 LPCM 2.0, HDR:HLG",
    1: "Default2: 4K60 420 LPCM 2.0",
    2: "Default3: 4K30 444 LPCM 2.0",
    3: "Default4: 1080P60 444 LPCM 2.0",
    4: "Default5: 4K60 444 DTS 5.1, HDR:HLG",
    5: "Default6: 4K60 420 DTS 5.1",
    6: "Default7: 4K30 444 DTS 5.1",
    7: "Default8: 1080P60 444 DTS 5.1",
    8: "User1",
    9: "User2",
    10: "User3",
    11: "User4",
    12: "Output1",
    13: "Output2",
    14: "Output3",
    15: "Output4",
    16: "Temp",
}

# Map from 0-based EDID index to the 1-based edid_source used by the library API.
EDID_INDEX_TO_SOURCE: dict[int, int] = {i: i + 1 for i in range(17)}
EDID_SOURCE_TO_INDEX: dict[int, int] = {v: k for k, v in EDID_INDEX_TO_SOURCE.items()}
