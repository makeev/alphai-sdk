"""Measure look-ahead bias in a news backtest using a frozen NVDA and AMD sample."""

import argparse
import csv
import sys
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from pathlib import Path

SAMPLE = Path(__file__).with_name("nvda-amd-news-2026-12-07.csv")
START = time(19, 0)


@dataclass
class Counts:
    published: int = 0
    late: int = 0

    @property
    def before(self) -> int:
        return self.published - self.late


def utc(value: str) -> datetime:
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Include a UTC offset in each timestamp")
    return stamp.astimezone(timezone.utc)


def replay(
    rows: Iterable[dict[str, str]], cutoff: time, ticker: str | None = None
) -> tuple[dict[date, Counts], list[dict[str, str]]]:
    """Group by publication day, keeping days with zero matches in the report."""
    daily: dict[date, Counts] = defaultdict(Counts)
    excluded = []
    seen: set[str] = set()
    for row in rows:
        published = utc(row["time_published"])
        counts = daily[published.date()]
        if ticker and ticker not in row["matched_tickers"].split("+"):
            continue
        if not START <= published.time() < cutoff or row["uid"] in seen:
            continue
        seen.add(row["uid"])
        counts.published += 1

        # A receipt at 06:00 tomorrow is late for 21:00 today. Keep the date.
        decision = datetime.combine(published.date(), cutoff, tzinfo=timezone.utc)
        if utc(row["created_at"]) >= decision:
            counts.late += 1
            excluded.append({**row, "cutoff_utc": decision.isoformat()})
    return daily, excluded


def parse_cutoff(value: str) -> time:
    try:
        clock = datetime.strptime(value, "%H:%M").time()
    except ValueError:
        raise argparse.ArgumentTypeError("Use HH:MM, for example 20:30") from None
    if not time(19, 15) <= clock <= time(21, 0) or clock.minute % 5:
        raise argparse.ArgumentTypeError("Choose a five-minute step from 19:15 to 21:00 UTC")
    return clock


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticker", type=str.upper, choices=["NVDA", "AMD"], help="Default is both")
    parser.add_argument(
        "--cutoff",
        type=parse_cutoff,
        default="21:00",
        metavar="HH:MM",
        help="Daily UTC cutoff in five-minute steps from 19:15 to 21:00 (default)",
    )
    parser.add_argument("--excluded", action="store_true", help="Print late rows as CSV")
    args = parser.parse_args()

    with SAMPLE.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        daily, excluded = replay(reader, args.cutoff, args.ticker)
        if args.excluded:
            writer = csv.DictWriter(
                sys.stdout, [*(reader.fieldnames or []), "cutoff_utc"], lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(excluded)
            return

    print(f"{args.ticker or 'NVDA + AMD'} | 19:00 to before {args.cutoff:%H:%M} UTC")
    print("Date        Published   Before   At or after")
    for day, counts in sorted(daily.items()):
        print(f"{day}  {counts.published:9}  {counts.before:7}  {counts.late:12}")
    total = sum(day.published for day in daily.values())
    late = len(excluded)
    print(f"Total       {total:9}  {total - late:7}  {late:12}")
    if total:
        print(f"{late} of {total} articles arrived at or after the cutoff ({late / total:.1%}).")


if __name__ == "__main__":
    main()
