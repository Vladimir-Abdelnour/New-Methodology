"""Geographic ID standardization."""

from __future__ import annotations

import math
from typing import Optional

STATE_FIPS_TO_NAME: dict[str, str] = {
    "01": "Alabama",
    "02": "Alaska",
    "04": "Arizona",
    "05": "Arkansas",
    "06": "California",
    "08": "Colorado",
    "09": "Connecticut",
    "10": "Delaware",
    "11": "District of Columbia",
    "12": "Florida",
    "13": "Georgia",
    "15": "Hawaii",
    "16": "Idaho",
    "17": "Illinois",
    "18": "Indiana",
    "19": "Iowa",
    "20": "Kansas",
    "21": "Kentucky",
    "22": "Louisiana",
    "23": "Maine",
    "24": "Maryland",
    "25": "Massachusetts",
    "26": "Michigan",
    "27": "Minnesota",
    "28": "Mississippi",
    "29": "Missouri",
    "30": "Montana",
    "31": "Nebraska",
    "32": "Nevada",
    "33": "New Hampshire",
    "34": "New Jersey",
    "35": "New Mexico",
    "36": "New York",
    "37": "North Carolina",
    "38": "North Dakota",
    "39": "Ohio",
    "40": "Oklahoma",
    "41": "Oregon",
    "42": "Pennsylvania",
    "44": "Rhode Island",
    "45": "South Carolina",
    "46": "South Dakota",
    "47": "Tennessee",
    "48": "Texas",
    "49": "Utah",
    "50": "Vermont",
    "51": "Virginia",
    "53": "Washington",
    "54": "West Virginia",
    "55": "Wisconsin",
    "56": "Wyoming",
}

STATE_NAME_TO_FIPS = {v: k for k, v in STATE_FIPS_TO_NAME.items()}

STATE_FIPS_TO_ABBR = {
    "01": "AL",
    "02": "AK",
    "04": "AZ",
    "05": "AR",
    "06": "CA",
    "08": "CO",
    "09": "CT",
    "10": "DE",
    "11": "DC",
    "12": "FL",
    "13": "GA",
    "15": "HI",
    "16": "ID",
    "17": "IL",
    "18": "IN",
    "19": "IA",
    "20": "KS",
    "21": "KY",
    "22": "LA",
    "23": "ME",
    "24": "MD",
    "25": "MA",
    "26": "MI",
    "27": "MN",
    "28": "MS",
    "29": "MO",
    "30": "MT",
    "31": "NE",
    "32": "NV",
    "33": "NH",
    "34": "NJ",
    "35": "NM",
    "36": "NY",
    "37": "NC",
    "38": "ND",
    "39": "OH",
    "40": "OK",
    "41": "OR",
    "42": "PA",
    "44": "RI",
    "45": "SC",
    "46": "SD",
    "47": "TN",
    "48": "TX",
    "49": "UT",
    "50": "VT",
    "51": "VA",
    "53": "WA",
    "54": "WV",
    "55": "WI",
    "56": "WY",
}

ABBR_TO_STATE_FIPS = {v: k for k, v in STATE_FIPS_TO_ABBR.items()}


def to_str(value: object) -> Optional[str]:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    s = str(value).strip()
    if s == "" or s.lower() == "nan":
        return None
    if "." in s:
        try:
            s = str(int(float(s)))
        except ValueError:
            pass
    return s


def _digits(raw: object) -> Optional[str]:
    s = to_str(raw)
    if s is None:
        return None
    digits = "".join(ch for ch in s if ch.isdigit())
    return digits or None


def standardize_tract_id(raw: object) -> Optional[str]:
    s = to_str(raw)
    if s is None:
        return None
    if s.startswith("1400000US") and len(s) >= 11:
        s = s[-11:]
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) >= 11:
        s = digits[-11:]
    elif digits:
        s = digits
    else:
        return None
    if not s.isdigit():
        return None
    return s.zfill(11)


def standardize_county_id(raw: object) -> Optional[str]:
    digits = _digits(raw)
    if digits is None:
        return None
    if len(digits) > 5:
        digits = digits[-5:]
    return digits.zfill(5)


def standardize_state_fips(raw: object) -> Optional[str]:
    digits = _digits(raw)
    if digits is None:
        return None
    if len(digits) > 2:
        digits = digits[-2:]
    return digits.zfill(2)


def standardize_zip(raw: object) -> Optional[str]:
    digits = _digits(raw)
    if digits is None:
        return None
    if len(digits) > 5:
        digits = digits[-5:]
    return digits.zfill(5)


def standardize_block_geoid(raw: object) -> Optional[str]:
    digits = _digits(raw)
    if digits is None:
        return None
    if len(digits) >= 15:
        digits = digits[-15:]
    return digits.zfill(15)
