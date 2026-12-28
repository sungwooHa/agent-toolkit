"""Synthetic portability checks; never persist local telemetry."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('stats', ROOT / 'skills/stats/stats.py')
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)


class StatsTests(unittest.TestCase):
    def test_missing_orca_is_unavailable(self):
        with patch.dict(stats.os.environ, {}, clear=True), patch.object(stats.shutil, 'which', return_value=None):
            self.assertIsNone(stats.get_orca_items())

    def test_failed_orca_is_unavailable(self):
        with patch.object(stats.shutil, 'which', return_value='orca'), patch.object(stats, 'run', return_value='not json'):
            self.assertIsNone(stats.get_orca_items())

    def test_tasks_are_filtered(self):
        payload = '{"result":{"items":[{"number":1,"title":"Example task","status":"in_progress"},{"status":"done"}]}}'
        with patch.object(stats.shutil, 'which', return_value='orca'), patch.object(stats, 'run', return_value=payload):
            self.assertEqual([x['title'] for x in stats.get_orca_items()], ['Example task'])

    def test_measurement_failure_is_not_zero(self):
        with patch.object(stats, 'run', return_value=''):
            with self.assertRaises(RuntimeError):
                stats.get_cpu()
            with self.assertRaises(RuntimeError):
                stats.get_ram()

    def test_disk_capacity_is_detected(self):
        with patch.object(stats.shutil, 'disk_usage', return_value=(1024**4, 256*1024**3, 768*1024**3)):
            disk = stats.get_ssd()
            self.assertEqual(disk['total_gb'], 1024)
            self.assertEqual(disk['used_pct'], 25)


if __name__ == '__main__':
    unittest.main()
