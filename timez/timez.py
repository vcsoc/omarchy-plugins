#!/usr/bin/env python3
"""Offline world-clock snapshots and city search for the Timez plugin."""

from __future__ import annotations

import gzip
import json
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

ZONEINFO_DIR = Path("/usr/share/zoneinfo")


def _read_country_names() -> dict[str, str]:
    countries: dict[str, str] = {}
    try:
        for raw_line in (ZONEINFO_DIR / "iso3166.tab").read_text(encoding="utf-8").splitlines():
            if raw_line and not raw_line.startswith("#"):
                code, name = raw_line.split("\t", 1)
                countries[code] = name
    except (OSError, ValueError):
        pass
    return countries


def city_catalog() -> list[dict[str, object]]:
    """Return every representative city in the installed IANA tz database."""
    countries = _read_country_names()
    cities: list[dict[str, object]] = []
    try:
        lines = (ZONEINFO_DIR / "zone.tab").read_text(encoding="utf-8").splitlines()
        for raw_line in lines:
            if not raw_line or raw_line.startswith("#"):
                continue
            columns = raw_line.split("\t")
            if len(columns) < 3:
                continue
            country_code, _, timezone_id = columns[:3]
            location_parts = [part.replace("_", " ") for part in timezone_id.split("/")[1:]]
            city = location_parts[-1] if location_parts else timezone_id
            area = " · ".join(location_parts[:-1])
            country = countries.get(country_code, country_code)
            description = " · ".join(part for part in (country, area) if part)
            cities.append({
                "timezone": timezone_id,
                "city": city,
                "country": country,
                "description": description,
            })
    except OSError:
        # Minimal installations may omit zone.tab. available_timezones still
        # gives us a complete searchable set of installed IANA identifiers.
        for timezone_id in available_timezones():
            if "/" not in timezone_id or timezone_id.startswith(("Etc/", "SystemV/", "posix/", "right/")):
                continue
            parts = [part.replace("_", " ") for part in timezone_id.split("/")]
            cities.append({
                "timezone": timezone_id,
                "city": parts[-1],
                "country": parts[0],
                "description": " · ".join(parts[:-1]),
            })
    # GeoNames adds ordinary cities that are not IANA zone identifiers (for
    # example San Francisco, whose canonical zone is America/Los_Angeles).
    # The compact bundled extract contains cities with 15,000+ residents.
    city_data = Path(__file__).with_name("cities.tsv.gz")
    try:
        with gzip.open(city_data, "rt", encoding="utf-8") as source:
            for raw_line in source:
                name, ascii_name, country_code, timezone_id, population = raw_line.rstrip("\n").split("\t")
                country = countries.get(country_code, country_code)
                cities.append({
                    "timezone": timezone_id,
                    "city": name,
                    "country": country,
                    "description": country,
                    "population": int(population),
                    "searchName": ascii_name,
                })
    except (OSError, ValueError):
        pass

    # Prefer the richer GeoNames row where the same city appeared in zone.tab.
    unique: dict[tuple[str, str], dict[str, object]] = {}
    for item in cities:
        key = (item["city"].casefold(), item["timezone"])
        if key not in unique or int(item.get("population", 0)) > int(unique[key].get("population", 0)):
            unique[key] = item
    return list(unique.values())


def _search_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return " ".join(normalized.casefold().replace("_", " ").split())


def search_cities(query: str) -> list[dict[str, object]]:
    query = _search_text(query)
    if not query:
        return []

    matches: list[tuple[int, int, str, dict[str, object]]] = []
    for item in city_catalog():
        city = _search_text(str(item["city"]))
        alternate_city = _search_text(str(item.get("searchName", "")))
        timezone_id = _search_text(str(item["timezone"]))
        country = _search_text(str(item["country"]))
        # Ordinary city searches must not match thousands of other cities just
        # because they share a zone such as Europe/London. Include the zone ID
        # only once the input looks like an IANA path.
        searchable = f"{city} {alternate_city} {country}"
        if "/" in query:
            searchable += f" {timezone_id}"
        if query not in searchable:
            continue
        if city == query or alternate_city == query:
            score = 0
        elif city.startswith(query) or alternate_city.startswith(query):
            score = 1
        elif any(word.startswith(query) for word in city.split()):
            score = 2
        elif query in city or query in alternate_city:
            score = 3
        elif country.startswith(query):
            score = 4
        else:
            score = 5
        matches.append((score, -int(item.get("population", 0)), city, item))

    matches.sort(key=lambda match: (match[0], match[1], match[2], match[3]["timezone"]))
    output = []
    # The complete catalog is searched, but the popup only renders the best
    # matches. Bounding stdout keeps every keystroke responsive, including
    # broad one-letter searches.
    for _, _, _, item in matches[:50]:
        output.append({key: value for key, value in item.items() if key not in ("population", "searchName")})
    return output


def clock_snapshot(travel_hours: int, configured: list[object]) -> dict[str, object]:
    instant = datetime.now(timezone.utc) + timedelta(hours=travel_hours)
    local_date = instant.astimezone().date()
    result = []

    for item in configured:
        if not isinstance(item, dict):
            continue
        timezone_id = str(item.get("timezone", "")).strip()
        label = str(item.get("label", "")).strip() or timezone_id.rsplit("/", 1)[-1].replace("_", " ")
        emoji = str(item.get("emoji", "")).strip()
        try:
            zoned = instant.astimezone(ZoneInfo(timezone_id))
            offset = zoned.utcoffset() or timedelta(0)
            result.append({
                "timezone": timezone_id,
                "label": label,
                "emoji": emoji,
                "valid": True,
                "hour": zoned.hour,
                "minute": zoned.minute,
                "weekday": zoned.strftime("%A"),
                "date": zoned.strftime("%b %-d"),
                "dayDelta": (zoned.date() - local_date).days,
                "abbreviation": zoned.tzname() or "",
                "utcOffsetMinutes": round(offset.total_seconds() / 60),
            })
        except (ZoneInfoNotFoundError, ValueError):
            result.append({
                "timezone": timezone_id,
                "label": label,
                "emoji": emoji,
                "valid": False,
                "error": "Unknown time zone",
            })

    return {"travelHours": travel_hours, "zones": result}


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "cities":
        query = sys.argv[2] if len(sys.argv) > 2 else ""
        print(json.dumps({"query": query, "cities": search_cities(query)}, ensure_ascii=False))
        return 0

    try:
        travel_hours = int(sys.argv[1])
        configured = json.loads(sys.argv[2])
        if not isinstance(configured, list):
            raise ValueError("zones must be a list")
    except (IndexError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error), "zones": []}))
        return 2

    print(json.dumps(clock_snapshot(travel_hours, configured), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
