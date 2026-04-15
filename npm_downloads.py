from __future__ import annotations

from datetime import date, datetime, timedelta
import re
from typing import Iterable
from urllib.parse import quote

import pandas as pd
import requests

REGISTRY_BASE_URL = "https://registry.npmjs.org"
DOWNLOADS_BASE_URL = "https://api.npmjs.org"

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": "compare-downloads/0.1.0"})


def _fetch_json(url: str) -> dict:
    response = _SESSION.get(url, timeout=30)
    response.raise_for_status()
    return response.json()


def _registry_url(package_name: str) -> str:
    return f"{REGISTRY_BASE_URL}/{quote(package_name, safe='')}"


def _downloads_url(package_name: str, start: date, end: date) -> str:
    return (
        f"{DOWNLOADS_BASE_URL}/downloads/range/"
        f"{start.isoformat()}:{end.isoformat()}/{package_name}"
    )


def _versions_url(package_name: str) -> str:
    encoded_name = quote(package_name, safe="@")
    return f"{DOWNLOADS_BASE_URL}/versions/{encoded_name}/last-week"


def _point_last_week_url(package_name: str) -> str:
    encoded_name = quote(package_name, safe="@")
    return f"{DOWNLOADS_BASE_URL}/downloads/point/last-week/{encoded_name}"


def get_packument(package_name: str) -> dict:
    return _fetch_json(_registry_url(package_name))


def get_package_created_date(package_name: str) -> date:
    packument = get_packument(package_name)
    return _parse_registry_timestamp(packument["time"]["created"])


def get_version_release_date(package_name: str, version: str) -> date:
    packument = get_packument(package_name)
    return _parse_registry_timestamp(packument["time"][version])


def _parse_registry_timestamp(value: str) -> date:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).date()


def _iter_date_chunks(
    start: date,
    end: date,
    *,
    max_days_per_chunk: int = 365,
) -> Iterable[tuple[date, date]]:
    chunk_start = start
    while chunk_start <= end:
        chunk_end = min(chunk_start + timedelta(days=max_days_per_chunk - 1), end)
        yield chunk_start, chunk_end
        chunk_start = chunk_end + timedelta(days=1)


def fetch_daily_downloads(
    package_name: str,
    start: date,
    end: date,
) -> pd.DataFrame:
    daily_frames: list[pd.DataFrame] = []

    for chunk_start, chunk_end in _iter_date_chunks(start, end):
        payload = _fetch_json(_downloads_url(package_name, chunk_start, chunk_end))
        daily_frame = pd.DataFrame(payload["downloads"])
        daily_frames.append(daily_frame)

    if not daily_frames:
        return pd.DataFrame(columns=["day", "downloads", "package"])

    daily = (
        pd.concat(daily_frames, ignore_index=True)
        .drop_duplicates(subset=["day"])
        .sort_values("day")
    )
    daily["day"] = pd.to_datetime(daily["day"])
    daily["downloads"] = daily["downloads"].astype("int64")

    full_range = pd.date_range(start=start, end=end, freq="D")
    daily = (
        daily.set_index("day")
        .reindex(full_range, fill_value=0)
        .rename_axis("day")
        .reset_index()
    )
    daily["package"] = package_name

    return daily


def build_weekly_series(
    package_labels: dict[str, str],
    start: date,
    end: date,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    weekly_frames: list[pd.DataFrame] = []
    metadata_rows: list[dict[str, object]] = []

    for label, package_name in package_labels.items():
        created_date = get_package_created_date(package_name)
        query_start = max(start, created_date)
        daily = fetch_daily_downloads(package_name, query_start, end)
        weekly = (
            daily.set_index("day")["downloads"]
            .resample("W-SUN")
            .sum()
            .rename(label)
            .to_frame()
            .reset_index()
            .rename(columns={"day": "week_ending"})
        )
        weekly_frames.append(weekly)
        metadata_rows.append(
            {
                "label": label,
                "package": package_name,
                "created_date": created_date,
                "query_start": query_start,
            }
        )

    combined = None
    for weekly_frame in weekly_frames:
        if combined is None:
            combined = weekly_frame
        else:
            combined = combined.merge(weekly_frame, on="week_ending", how="outer")

    if combined is None:
        combined = pd.DataFrame(columns=["week_ending", *package_labels])

    week_index = pd.date_range(start=start, end=end, freq="W-SUN")
    combined = (
        combined.set_index("week_ending")
        .reindex(week_index, fill_value=0)
        .rename_axis("week_ending")
        .reset_index()
        .sort_values("week_ending")
    )

    metadata = pd.DataFrame(metadata_rows).sort_values("label").reset_index(drop=True)
    return combined, metadata


_STABLE_SEMVER_RE = re.compile(r"^(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)(?:\+.*)?$")


def fetch_last_week_version_downloads(package_name: str) -> dict[str, int]:
    payload = _fetch_json(_versions_url(package_name))
    return payload["downloads"]


def fetch_last_week_package_downloads(package_name: str) -> int:
    payload = _fetch_json(_point_last_week_url(package_name))
    return int(payload["downloads"])


def _stable_major(version: str) -> int | None:
    match = _STABLE_SEMVER_RE.match(version)
    if not match:
        return None
    return int(match.group("major"))


def sum_stable_major_downloads_for_last_week(
    package_name: str,
    *,
    majors: Iterable[int] | None = None,
    min_major: int | None = None,
) -> int:
    major_set = set(majors) if majors is not None else None
    total = 0

    for version, downloads in fetch_last_week_version_downloads(package_name).items():
        major = _stable_major(version)
        if major is None:
            continue
        if major_set is not None and major not in major_set:
            continue
        if min_major is not None and major < min_major:
            continue
        total += int(downloads)

    return total


def build_last_week_comparison() -> pd.DataFrame:
    rows = [
        {
            "label": "@tanstack/react-start",
            "downloads": fetch_last_week_package_downloads("@tanstack/react-start"),
            "source": "package total",
        },
        {
            "label": "@tanstack/react-router",
            "downloads": fetch_last_week_package_downloads("@tanstack/react-router"),
            "source": "package total",
        },
        {
            "label": "next@>=14",
            "downloads": sum_stable_major_downloads_for_last_week("next", min_major=14),
            "source": "stable versions",
        },
    ]

    react_router_majors, _ = build_major_breakdown_for_last_week("react-router", majors=[5, 6, 7])
    for row in react_router_majors.to_dict("records"):
        rows.append(
            {
                "label": row["range_label"],
                "downloads": int(row["downloads"]),
                "source": "stable versions",
            }
        )

    comparison = pd.DataFrame(rows).sort_values("downloads", ascending=False).reset_index(drop=True)
    return comparison


def build_major_breakdown_for_last_week(
    package_name: str,
    majors: Iterable[int],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw_downloads = fetch_last_week_version_downloads(package_name)
    major_set = set(majors)
    bucket_rows: list[dict[str, object]] = []
    version_rows: list[dict[str, object]] = []

    for version, downloads in raw_downloads.items():
        match = _STABLE_SEMVER_RE.match(version)
        if not match:
            continue

        major = int(match.group("major"))
        if major not in major_set:
            continue

        bucket_rows.append({"major": major, "downloads": int(downloads)})
        version_rows.append(
            {
                "major": major,
                "version": version,
                "downloads": int(downloads),
            }
        )

    major_breakdown = (
        pd.DataFrame(bucket_rows)
        .groupby("major", as_index=False)["downloads"]
        .sum()
        .sort_values("major")
    )
    major_breakdown["range_label"] = major_breakdown["major"].map(lambda major: f"react-router@^{major}")

    version_breakdown = (
        pd.DataFrame(version_rows)
        .sort_values(["major", "downloads"], ascending=[True, False])
        .reset_index(drop=True)
    )

    return major_breakdown, version_breakdown
