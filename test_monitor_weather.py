import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path

from monitor_weather import MAX_AGE_HOURS, validate


class FreshnessTests(unittest.TestCase):
    def setUp(self):
        old = os.getcwd()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, old)
        os.chdir(tmp.name)
        Path("data").mkdir()
        self.now = dt.datetime(2026, 12, 23, 12, tzinfo=dt.timezone.utc)
        self.write(1, 1)

    def write(self, operational_age, ensemble_age):
        def stamp(age):
            return (self.now - dt.timedelta(hours=age)).isoformat()
        Path("data/latest.json").write_text(json.dumps({
            "retrieved_utc": stamp(operational_age),
            "model_status": {str(i): {"status": "ok"} for i in range(11)},
        }))
        ensemble = {str(i): {} for i in range(5)}
        for name in ("ECMWF IFS", "GFS GEFS"):
            ensemble[name] = {"status": "ok", "daily": [
                {"rain_mm": {"probabilities": {"1.0": 50}}} for _ in range(7)
            ]}
        Path("data/ensemble_latest.json").write_text(json.dumps({
            "retrieved_utc": stamp(ensemble_age), "models": ensemble
        }))

    def test_fresh_no_recovery(self):
        self.assertEqual(MAX_AGE_HOURS, 4)
        validate(self.now)

    def test_four_hours_is_accepted(self):
        self.write(4, 4)
        validate(self.now)

    def test_stale_operational_triggers_recovery(self):
        self.write(4.01, 1)
        with self.assertRaisesRegex(RuntimeError, r"latest.json is stale"):
            validate(self.now)

    def test_stale_ensemble_triggers_recovery(self):
        self.write(1, 4.01)
        with self.assertRaisesRegex(RuntimeError, r"ensemble_latest.json is stale"):
            validate(self.now)

    def test_missing_data_triggers_recovery(self):
        Path("data/latest.json").unlink()
        with self.assertRaises(RuntimeError):
            validate(self.now)

    def test_invalid_future_data_triggers_recovery(self):
        self.write(-1, 1)
        with self.assertRaises(RuntimeError):
            validate(self.now)


if __name__ == "__main__":
    unittest.main()
