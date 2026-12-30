import csv
import tempfile
import unittest
from pathlib import Path

from evaluation.__main__ import EXAMPLE, MAIN_KEYS, read_predictions, run
from evaluation.data import load
from evaluation.scoring import diagnostic_report, score


def select(rows, *, arm="plain", rule="main", system="A", sample="paired", tier="SML"):
    return next(r for r in rows if (r["arm"], r["rule"], r["system"], r["sample"], r["tier"])
                == (arm, rule, system, sample, tier))


class ScoringTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dest = Path(temp.name)
        self.book = load(EXAMPLE)
        self.answers = read_predictions(EXAMPLE / "predictions.csv", MAIN_KEYS)

    def test_checked_unknown(self):
        rows, statuses, diag = run(EXAMPLE, self.dest)
        self.assertEqual(statuses, {"ok": 54})
        self.assertEqual(select(rows)["accuracy"], 100)
        self.assertEqual(select(rows, rule="check_unknown")["accuracy"], 50)
        self.assertEqual(select(rows, rule="unknown_fact")["accuracy"], 0)
        self.assertEqual(select(rows, arm="eight")["lost"], 3)
        self.assertEqual(diag, {"links": 9, "tasks": 3, "valid": 3, "correct": 2})
        with (self.dest / "diagnosis.csv").open(encoding="utf-8-sig", newline="") as f:
            diagnosis = {r["reader"]: r for r in csv.DictReader(f)}
        self.assertEqual(diagnosis["A"]["outcome"], "partial")
        self.assertEqual(diagnosis["A"]["wrong_labels"], "COMP")
        self.assertEqual(diagnosis["B"]["outcome"], "all_correct")

    def test_missing_answer_is_not_unknown(self):
        self.answers["B", "original", "SUN-Q1", "S"] = {"status": "skipped", "answer": ""}
        rows, counts, _ = score(self.book, self.answers, self.dest)
        self.assertEqual(counts["skipped"], 1)
        self.assertEqual(select(rows, sample="available")["n"], 6)
        self.assertEqual(select(rows, sample="available", system="B", arm="original")["n"], 5)
        self.assertEqual(select(rows)["n"], 5)
        self.assertEqual(select(rows, sample="balanced")["n"], 3)

    def test_incomplete_slot_grid_is_rejected(self):
        self.answers.popitem()
        with self.assertRaisesRegex(ValueError, "answer slots"):
            score(self.book, self.answers, self.dest)

    def test_bad_evidence_is_rejected(self):
        self.book.questions["SUN-Q2"]["evidence"][0]["quote"] = "Missing passage"
        with self.assertRaisesRegex(ValueError, "Evidence missing"):
            self.book.validate()

    def test_missing_probe_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Diagnostic selection"):
            diagnostic_report(self.book, self.answers, {}, self.dest)

    def test_no_probe_is_needed_when_main_answers_are_correct(self):
        for (_, _, qid, _), row in self.answers.items():
            if qid in self.book.questions:
                row["answer"] = self.book.questions[qid]["gold"]
        self.assertEqual(diagnostic_report(self.book, self.answers, {}, self.dest)["tasks"], 0)

    def test_bad_predictions_are_rejected(self):
        p = self.dest / "bad.csv"
        header = "system,arm,qid,tier,status,answer\n"
        valid = "A,plain,SUN-Q1,S,ok,unknown\n"
        for data in [valid + valid, "A,plain,SUN-Q1,S,ok,\n", "A,plain,SUN-Q1,S,skipped,yes\n"]:
            with self.subTest(row=data), self.assertRaises(ValueError):
                p.write_text(header + data, encoding="utf8")
                read_predictions(p, MAIN_KEYS)
