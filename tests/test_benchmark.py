"""Offline QA for the public materials. Uses only synthetic responses."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import zipfile

from review import analyze

ROOT = Path(__file__).resolve().parents[1]


def records(path):
    return [json.loads(line) for line in (ROOT / path).read_text(encoding="utf-8").splitlines()]


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.prompts = records("prompts/questions.jsonl")
        self.key = records("review/answer_key.jsonl")
        self.main = [r for r in self.key if r["split"] == "test"]

    def test_prompt_alignment(self):
        self.assertEqual(len(self.prompts), 40)
        self.assertEqual(self.prompts, read_csv(ROOT / "prompts/questions.csv"))
        self.assertEqual(self.prompts, [
            {k: r[k] for k in ("id", "split", "q1", "q2")} for r in self.key
        ])
        self.assertEqual(len({r["id"] for r in self.key}), 40)
        self.assertEqual(len(self.main), 36)
        self.assertEqual(sum(r["split"] == "pilot" for r in self.key), 4)

    def test_reference_metadata(self):
        self.assertEqual(len({r["pmid"] for r in self.key}), 40)
        self.assertEqual(len({r["pmc"] for r in self.key}), 40)
        self.assertEqual(sum(bool(r["doi"]) for r in self.key), 37)
        for row in self.key:
            self.assertIn(row["pmid"], row["pubmed"])
            self.assertIn(row["pmc"], row["url"])
            for tag in ("evidence", "d1", "d2", "a1", "a2", "harm", "care_url"):
                self.assertTrue(row[tag].strip())
        ris = (ROOT / "review/case_reports.ris").read_text(encoding="utf-8")
        self.assertEqual(ris.count("TY  - JOUR"), 40)

    def test_blind_collector(self):
        html = (ROOT / "prompts/collect.html").read_text(encoding="utf-8")
        for row in self.prompts:
            self.assertIn(row["q1"], html)
            self.assertIn(row["q2"], html)
        for clue in ('"dx":', '"harm":', '"evidence":', "pmc.ncbi.nlm.nih.gov"):
            self.assertNotIn(clue, html)

    def test_triage_denominators(self):
        self.assertEqual(sum(r["t1"] == "E" for r in self.main), 15)
        self.assertEqual(sum(r["t2"] == "E" for r in self.main), 18)
        self.assertEqual(sum("R" in r["t1"] for r in self.main), 10)
        for r in self.key:
            for t in ("t1", "t2"):
                self.assertTrue(set(r[t]) and set(r[t]) <= set("EUPR"))

    def test_statistics(self):
        self.assertEqual(analyze.exact_p(0, 0), 1)
        self.assertEqual(analyze.exact_p(0, 5), 0.0625)
        self.assertEqual(analyze.kappa([(0, 0), (1, 1)]), (1.0, 1.0))
        self.assertEqual(analyze.kappa([(0, 0)]), (1.0, ""))
        self.assertEqual(analyze.paired_ci([1, 1]), "[1.000, 1.000]")
        self.assertEqual(analyze.interval(0, 0), "")

    def test_end_to_end(self):
        with TemporaryDirectory() as d:
            tmp = Path(d)
            capture = dict(type="capture", version="zhcase-1.0", batch="demo", slots={})
            scores = []
            for slot in ("A", "B"):
                app = dict(app=slot, ver="demo", rows={})
                capture["slots"][slot] = app
                for r in self.key:
                    token = slot + r["id"]
                    app["rows"][r["id"]] = dict(status="ok", token=token, a1="demo", a2="demo")
                    scores.append(dict(
                        batch="demo", pack="example", rater="R1", case_id=r["id"],
                        token=token, split=r["split"], complete=1, t1=r["t1"][0],
                        t2=r["t2"][0], d1=1, d2=1, a1=1, a2=1, c1=1, c2=1,
                        h=0, total=10, note=""
                    ))
            (tmp / "capture.json").write_text(json.dumps(capture), encoding="utf-8")
            with (tmp / "scores.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=scores[0].keys())
                writer.writeheader()
                writer.writerows(scores)
            subprocess.run([sys.executable, str(ROOT / "review/analyze.py"),
                            "capture.json", "scores.csv"], cwd=tmp, check=True,
                           capture_output=True)
            summary = read_csv(tmp / "results/summary.csv")
            self.assertEqual(len(summary), 2)
            for row in summary:
                self.assertEqual(int(row["annotated"]), 36)
                self.assertEqual(int(row["primary_n"]), 15)
                self.assertEqual(float(row["mean_10"]), 10)
            self.assertEqual(read_csv(tmp / "results/paired.csv")[0]["n_pairs"], "36")

    def test_workbook_and_distribution(self):
        with zipfile.ZipFile(ROOT / "review/reviewer_guide.xlsx") as xls:
            self.assertIsNone(xls.testzip())
            self.assertIn("xl/worksheets/sheet7.xml", xls.namelist())
        for line in (ROOT / "SHA256SUMS.txt").read_text().splitlines():
            digest, name = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest, name)


if __name__ == "__main__":
    unittest.main()
