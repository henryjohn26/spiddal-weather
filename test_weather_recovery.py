"""Offline regression tests for the publication freshness gate."""
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from monitor_weather import validate

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old = Path.cwd()
        os.chdir(self.temp.name)
        Path("data").mkdir()
        self.now = dt.datetime(2026, 12, 9, 12, tzinfo=dt.timezone.utc)
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(os.chdir, self.old)

    def publish(self, operational_age=1, ensemble_age=1, usable=15, healthy=11):
        def stamp(age):
            return (self.now - dt.timedelta(hours=age)).isoformat()
        Path("data/latest.json").write_text(json.dumps({
            "retrieved_utc": stamp(operational_age),
            "model_status": {str(i): {"status": "ok"} for i in range(healthy)}
        }))
        models = {name: {"status": "ok", "daily": [
            {"rain_mm": {"probabilities": {"1.0": 50}}} for _ in range(usable)
        ]} for name in ("ECMWF IFS", "GFS GEFS", "ICON Europe", "ICON Global", "GEM GEPS", "UKMO Global", "UKMO UK")}
        Path("data/ensemble_latest.json").write_text(json.dumps({
            "retrieved_utc": stamp(ensemble_age), "models": models
        }))

    def test_fresh_data_skips_recovery(self):
        self.publish()
        validate(self.now)

    def test_either_stale_file_requires_recovery(self):
        for ages in ((9, 1), (1, 9), (9, 9)):
            with self.subTest(ages=ages):
                self.publish(*ages)
                with self.assertRaises(RuntimeError):
                    validate(self.now)

    def test_recovery_requires_fresh_valid_publication(self):
        self.publish(9, 9)
        with self.assertRaises(RuntimeError):
            validate(self.now)
        self.publish(0, 0)
        validate(self.now)

    def test_incomplete_or_corrupt_publication_fails(self):
        self.publish(usable=6)
        with self.assertRaises(RuntimeError):
            validate(self.now)
        self.publish(healthy=7)
        with self.assertRaises(RuntimeError):
            validate(self.now)
        self.publish()
        Path("data/latest.json").write_text("invalid")
        with self.assertRaises(RuntimeError):
            validate(self.now)

    def test_future_timestamp_fails(self):
        self.publish(-1, 1)
        with self.assertRaises(RuntimeError):
            validate(self.now)

if __name__ == "__main__":
    unittest.main()
