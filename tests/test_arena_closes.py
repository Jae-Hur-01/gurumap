import json
import unittest
from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest.mock import patch

from scripts.fetch_arena_closes import SYMBOLS, build_feed, fetch_bars, session_date


class ArenaClosesTest(unittest.TestCase):
    def test_daily_request_and_timestamp(self):
        when = datetime(2026, 12, 29, 7, tzinfo=timezone.utc)
        with patch("scripts.fetch_arena_closes.urlopen", return_value=BytesIO(b'{"data":[]}')) as opener:
            self.assertEqual(fetch_bars("VOO", "example-key", when), [])
            request = opener.call_args.args[0]
        self.assertIn("interval=1d", request.full_url)
        self.assertIn("adjust=splits", request.full_url)
        self.assertIn("prepost=false", request.full_url)
        self.assertNotIn("example-key", request.full_url)
        self.assertEqual(request.get_header("Authorization"), "apikey example-key")
        for hour in [0, 5, 14]:
            stamp = datetime(2026, 12, 28, hour, tzinfo=timezone.utc).timestamp()
            self.assertEqual(session_date(stamp), "2026-12-28")

    def test_feed_requires_every_expected_session(self):
        first = datetime(2026, 11, 20, tzinfo=timezone.utc)
        days = [first + timedelta(days=i) for i in range(45)]
        sessions = [day for day in days if day.weekday() < 5 and day.day != 25]
        dates = [day.date().isoformat() for day in sessions]
        bars = {s: [{"t": int(day.timestamp()), "c": 100} for day in days] for s in SYMBOLS}
        feed = build_feed(bars, dates)
        self.assertEqual([row["date"] for row in feed["sessions"]], dates)
        self.assertNotIn("example-key", json.dumps(feed))
        for missing_day in [dates[6], dates[-1]]:
            partial = {**bars, "VOO": [bar for bar in bars["VOO"] if session_date(bar["t"]) != missing_day]}
            with self.assertRaisesRegex(ValueError, missing_day):
                build_feed(partial, dates)


if __name__ == "__main__":
    unittest.main()
