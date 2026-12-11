"""Check analysis calculations and paired-data validation."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from src.evaluation import load_trials, paired_comparisons, summarize
from src.simulation import TrialResult, write_results
from src.strategies import STRATEGIES
from src.contracts import MoveMode


def sample():
    return [
        TrialResult(seed, seed, strategy, mode.value,
                    "captured" if strategy == "belief" else "timeout",
                    2.0 if strategy == "belief" else 5.0, False, 20, 4,
                    4, 100, 2.0, 3.0)
        for seed in range(2)
        for mode in MoveMode
        for strategy in STRATEGIES
    ]


class EvaluationTests(unittest.TestCase):
    def read(self, rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trials.csv"
            write_results(path, rows)
            return load_trials(path)

    def test_balanced_input_and_summary(self):
        result = summarize(self.read(sample()))
        self.assertEqual(len(result), 12)
        self.assertEqual(result[0]["trials"], 6)
        self.assertEqual(result[0]["timeout_rate_pct"], 100)
        self.assertIsNone(result[0]["mean_capture_time_s"])
        self.assertEqual(result[2]["capture_rate_pct"], 100)
        self.assertEqual(result[2]["mean_capture_time_s"], 2)
        self.assertEqual(result[2]["mean_decision_ms"], 0.5)
        self.assertEqual(result[2]["mean_notice_ms"], 0.03)
        self.assertEqual(result[2]["policy_ms_per_sim_second"], 2.5)

    def test_paired_difference(self):
        results = paired_comparisons(self.read(sample()))
        pair = results[1]
        self.assertEqual(pair["candidate"], "belief")
        self.assertEqual(pair["candidate_only_capture"], 6)
        self.assertEqual(pair["baseline_only_capture"], 0)
        self.assertEqual(pair["capture_rate_difference_pp"], 100)

    def test_incomplete_rejected(self):
        with self.assertRaises(ValueError):
            self.read(sample()[:-1])

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            self.read(sample() + sample()[:1])

    def test_invalid_outcome_rejected(self):
        rows = sample()
        rows[0] = replace(rows[0], outcome="unknown")
        with self.assertRaises(ValueError):
            self.read(rows)


if __name__ == "__main__":
    unittest.main()
