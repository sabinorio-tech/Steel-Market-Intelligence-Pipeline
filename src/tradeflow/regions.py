from __future__ import annotations

import pandas as pd


WESTERN_EUROPE = {
    "Austria",
    "Belgium",
    "France",
    "Germany",
    "Luxembourg",
    "Netherlands",
    "Switzerland",
}
NORTHERN_EUROPE = {
    "Denmark",
    "Estonia",
    "Finland",
    "Iceland",
    "Ireland",
    "Latvia",
    "Lithuania",
    "Norway",
    "Sweden",
    "United Kingdom",
}
SOUTHERN_EUROPE = {
    "Albania",
    "Andorra",
    "Bosnia Herzegovina",
    "Croatia",
    "Cyprus",
    "Greece",
    "Italy",
    "Malta",
    "Montenegro",
    "North Macedonia",
    "Portugal",
    "Serbia",
    "Slovenia",
    "Spain",
}
EASTERN_EUROPE = {
    "Belarus",
    "Bulgaria",
    "Czechia",
    "Hungary",
    "Poland",
    "Republic of Moldova",
    "Romania",
    "Slovakia",
    "Ukraine",
}
NORTH_AMERICA = {"Canada", "Mexico", "USA", "United States"}
EAST_ASIA = {"China", "Japan", "Rep. of Korea", "South Korea", "China, Hong Kong SAR", "China, Macao SAR"}
SOUTHEAST_ASIA = {"Viet Nam", "Vietnam", "Thailand", "Indonesia", "Malaysia", "Philippines", "Singapore"}
MIDDLE_EAST = {
    "Türkiye",
    "Turkey",
    "United Arab Emirates",
    "UAE",
    "Saudi Arabia",
    "Israel",
    "Iran",
    "Iraq",
    "Qatar",
    "Kuwait",
}

REGION_GROUPS = {
    "Western Europe": WESTERN_EUROPE,
    "Northern Europe": NORTHERN_EUROPE,
    "Southern Europe": SOUTHERN_EUROPE,
    "Eastern Europe": EASTERN_EUROPE,
    "North America": NORTH_AMERICA,
    "East Asia": EAST_ASIA,
    "Southeast Asia": SOUTHEAST_ASIA,
    "Middle East": MIDDLE_EAST,
}

COUNTRY_NAME_ALIASES = {
    "AT": "Austria",
    "BE": "Belgium",
    "CH": "Switzerland",
    "CN": "China",
    "DE": "Germany",
    "FR": "France",
    "IT": "Italy",
    "JP": "Japan",
    "KR": "South Korea",
    "LU": "Luxembourg",
    "MX": "Mexico",
    "NL": "Netherlands",
    "SE": "Sweden",
    "TH": "Thailand",
    "TR": "Turkey",
    "AE": "UAE",
    "US": "United States",
    "VN": "Vietnam",
    "Rep. of Korea": "South Korea",
    "Türkiye": "Turkey",
    "United Arab Emirates": "UAE",
    "Viet Nam": "Vietnam",
    "USA": "United States",
    "Germany (incl. German Democratic Republic 'DD' from 1991)": "Germany",
    "Belgium (incl. Luxembourg 'LU' -> 1998)": "Belgium",
    "Italy (incl. San Marino 'SM' -> 1993)": "Italy",
    "France (incl. Saint Barthélemy 'BL' -> 2012; incl. French Guiana 'GF', Guadeloupe 'GP', Martinique 'MQ', Réunion 'RE' from 1997; incl. Mayotte 'YT' from 2014)": "France",
}


def normalize_country_name(value: object) -> str | None:
    """Return a stable country label while preserving unknown labels."""
    if pd.isna(value):
        return None
    text = str(value).strip()
    return COUNTRY_NAME_ALIASES.get(text, text)


def destination_region(country: object) -> str:
    """Map destination country names to broad regions used in the KPI."""
    normalized = normalize_country_name(country)
    if not normalized:
        return "Unknown"
    for region, countries in REGION_GROUPS.items():
        if normalized in countries:
            return region
    return "Other"
