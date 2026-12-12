"""Run offline with python3 -m unittest discover -s examples/news_backtest."""

import csv
import subprocess
import sys
import unittest
from datetime import date, time
from pathlib import Path
from tempfile import TemporaryDirectory

from backtest import Counts, replay

SCRIPT = Path(__file__).with_name("backtest.py").resolve()


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    with TemporaryDirectory() as workdir:
        return subprocess.run(
            [sys.executable, "-I", "-S", str(SCRIPT), *args],
            cwd=workdir,
            capture_output=True,
            text=True,
        )


class NewsBacktestTest(unittest.TestCase):
    def test_summary(self) -> None:
        for args, expected in [
            ([], [156, 92, 64]),
            (["--ticker", "NVDA"], [150, 87, 63]),
            (["--ticker", "AMD"], [15, 11, 4]),
            (["--cutoff", "20:30"], [128, 62, 66]),
        ]:
            with self.subTest(args=args):
                result = run_cli(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                total = next(
                    line for line in result.stdout.splitlines() if line.startswith("Total")
                )
                self.assertEqual([int(n) for n in total.split()[1:]], expected)

    def test_export_includes_next_day_receipts(self) -> None:
        result = run_cli("--ticker", "AMD", "--cutoff", "20:30", "--excluded")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.DictReader(result.stdout.splitlines()))
        self.assertEqual(len(rows), 3)
        overnight = next(row for row in rows if row["uid"] == "83dd96b4e3ee9399")
        self.assertEqual(overnight["cutoff_utc"], "2026-12-10T20:30:00+00:00")
        self.assertTrue(overnight["created_at"].startswith("2026-12-11T06:37:41"))

    def test_boundaries_and_duplicate_uid(self) -> None:
        at_start = {
            "uid": "shared",
            "matched_tickers": "AMD+NVDA",
            "time_published": "2026-12-07T14:00:00-05:00",
            "created_at": "2026-12-07T21:00:00Z",
        }
        at_end = {**at_start, "uid": "end", "time_published": "2026-12-07T21:00:00Z"}
        daily, excluded = replay([at_start, at_start, at_end], time(21), "NVDA")
        self.assertEqual(daily, {date(2026, 12, 7): Counts(published=1, late=1)})
        self.assertEqual([row["uid"] for row in excluded], ["shared"])

    def test_unsupported_cutoff(self) -> None:
        for cutoff in ("19:10", "20:32", "21:05", "20:99"):
            with self.subTest(cutoff=cutoff):
                self.assertEqual(run_cli("--cutoff", cutoff).returncode, 2)
