"""Decision aggregation and the ZL seed-zero artifact check used before summarizing."""
import csv
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import multiverse


class MultiverseTests(unittest.TestCase):
    def test_four_votes_and_three_stable_editions_required(self):
        with TemporaryDirectory() as tmp:
            indir = Path(tmp)
            for ed in multiverse.EDITIONS:
                for i in multiverse.SEEDS:
                    votes = {"sig_S1": i == 4, "sig_S2": i < 3}
                    cell = dict(edition=ed, experiment=1, seed_index=i, values={}, decisions=votes)
                    (indir / f"{ed}-{i}.json").write_text(json.dumps(cell))
            out = indir / "summary.csv"
            multiverse.summarize(indir, out)
            with out.open(newline="") as f:
                rows = {(r["decision"], r["edition"]): r for r in csv.DictReader(f)}
        self.assertEqual(rows["sig_S1", "ZL"]["seed_4"], "True")
        self.assertEqual(rows["sig_S1", "ZL"]["majority"], "False")
        self.assertEqual(rows["sig_S1", "all"]["verdict"], "edition-robust")
        self.assertEqual(rows["sig_S2", "IT"]["majority"], "unstable")
        self.assertEqual(rows["sig_S2", "all"]["verdict"], "edition-dependent")

    @unittest.skipUnless(os.environ.get("MULTIVERSE_ZL_CELL"), "requires a ZL seed-zero artifact")
    def test_original_zl_cell(self):
        cell = json.loads(Path(os.environ["MULTIVERSE_ZL_CELL"]).read_text())
        self.assertEqual((cell["edition"], cell["seed_index"]), ("ZL", 0))
        exp, values = cell["experiment"], cell["values"]
        index = Path(__file__).resolve().parents[1] / "data/index"

        def reference(filename, **match):
            with (index / filename).open(newline="") as f:
                row, = (r for r in csv.DictReader(f) if all(r[k] == v for k, v in match.items()))
            return row

        def check(actual, ref):
            for key, value in actual.items():
                with self.subTest(key=key):
                    if isinstance(value, str):
                        self.assertEqual(value, ref[key])
                    else:
                        self.assertAlmostEqual(value, float(ref[key]), delta=0.00005)

        if exp == 1:
            for name in ("S1", "S2"):
                ref = reference("herbal-order.csv", text="MS408-ZL-herbal", statistic=name)
                expected = [float(ref[k]) for k in ("same_pairs", "pairs", "null_mean_same_pairs", "p_one_sided")]
                self.assertEqual([values[name][k] for k in ("same_pairs", "pairs", "null_mean", "p")], expected)
        elif exp == 6:
            for name in ("B quire 13", "B quire 20", "B all"):
                check(values[name], reference("b-coupling-strata.csv", stratum=name))
            ref = reference("b-coupling-pairs.csv", text="B all", last_unit="y", first_unit="q")
            check({"top1_share": values["yq_share_raw_mi"]}, ref)  # y->q ranks first in ZL.
        elif exp == 7:
            for name, row in values["s1"].items():
                check(row, reference("yq-junctions.csv", currier="B", junction=name))
            check(values["s2"], reference("yq-complement.csv", currier="B", forms="pooled"))
            self.assertAlmostEqual(values["uncertain_share_yq"], 30 / 2521)
            self.assertAlmostEqual(values["uncertain_share_all"], 1317 / (15001 + 1317))
        elif exp == 12:
            for edge, label in (("end", "pre-gap vs line-final"), ("start", "post-gap vs line-initial")):
                check(values[edge], reference("drawing-gap.csv", currier="A+B", text="MS 408", comparison=label))
        else:
            self.fail(f"unexpected experiment {exp}")
        expected_decisions = {
            1: {"sig_S1": False, "sig_S2": False},
            6: {"q20_gt_q13": False},
            7: {"H1": True, "H2": False, "H3_rejected": True},
            12: {"end": "line-like", "start": "intermediate"},
        }
        self.assertEqual(cell["decisions"], expected_decisions[exp])


if __name__ == "__main__":
    unittest.main()
