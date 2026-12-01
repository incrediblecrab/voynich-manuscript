"""Manufactured protocol cases, including deliberately wrong-frame and foil challenges."""

import csv
import hashlib
import itertools
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import foldout_exposures as foldout

try:
    import cv2
    import numpy as np
    import PIL
    import pypdf
except ModuleNotFoundError as error:
    IMAGE_DEPENDENCY_ERROR = str(error)
else:
    IMAGE_DEPENDENCY_ERROR = ""


def canvas(oid="a", width=636, height=900):
    return dict(image_oid=oid, width_px=str(width), height_px=str(height),
                canvas_url=f"https://example.invalid/{oid}", pdf_page="1")


def page(name, quire, *oids):
    return dict(ivtff_page=name, quire=str(quire), candidate_image_oids=";".join(oids))


def registration(checkpoints=None, **changes):
    reg = dict(
        status="ok", view_to_pdf=[[1, 0, 0], [0, 1, 0]],
        pdf_wh=[636, 900], view_wh=[636, 900],
        local_check_xy=checkpoints if checkpoints is not None else [[105, 105], [106, 106]],
        reciprocal_matches=64, fit_candidates=32, withheld=32, fit_inliers=32,
        median_error=0.0, p90_error=0.0,
    )
    reg.update(changes)
    return reg


def boxes(count=6):
    return [[index, 100, 100, 10, 10] for index in range(count)]


def outcome(name, oid, qualified, role="candidate", cohort="target", shape="other", indices=None):
    row = dict(
        cohort=cohort, ivtff_page=name, quire="1", shape_class=shape, role=role,
        candidate_image_oids="a;b" if cohort == "target" else oid,
        image_oid=oid, foil_oid="z", source_records=6, positive_area_boxes=6,
        qualifies=qualified, registration_status="ok", comparison_status="qualifying",
        supported_boxes=3 if qualified else 0,
        supported_viewer_indices=indices if indices is not None else [0, 1, 2] if qualified else [],
    )
    if qualified is None:
        row.update(registration_status="unavailable_view", comparison_status="unassessed",
                   supported_boxes=None, supported_viewer_indices=None)
    return row


def controls(landscape=6, other=6, successes=None):
    rows = []
    total = landscape + other
    successes = total if successes is None else successes
    for index, shape in enumerate(["landscape"] * landscape + ["other"] * other):
        name = f"control{index}"
        rows.append(outcome(name, f"known{index}", index < successes, cohort="control", shape=shape))
        rows.append(outcome(name, "z", False, role="foil", cohort="control", shape=shape))
    return rows


class SelectionTests(unittest.TestCase):
    def test_control_hash_order_cap_shape_boundary_and_unique_oid(self):
        pages, canvases = {}, {}
        for shape, width in (("landscape", 1101), ("other", 1100)):
            for index in range(16):
                name, oid = f"{shape}{index}", f"{shape}-image{index}"
                pages[name] = page(name, 1, oid)
                canvases[oid] = canvas(oid, width, 1000)
        pages["duplicate"] = page("duplicate", 1, "landscape-image0")
        pages["not_runtime"] = page("not_runtime", 2, "not_runtime")
        canvases["not_runtime"] = canvas("not_runtime", 2000, 1000)
        pages["multi"] = page("multi", 2, "other-image0", "landscape-image1")
        runtime = set(pages) - {"not_runtime"}
        actual = foldout.select_controls(pages, canvases, runtime)
        expected = []
        used = set()
        for shape in foldout.SHAPES:
            candidates = sorted(
                (name for name in runtime if name != "multi"
                 and ("landscape" if int(canvases[pages[name]["candidate_image_oids"]]["width_px"]) > 1100
                      else "other") == shape),
                key=lambda name: hashlib.sha256(("foldout-control-v1/" + name).encode()).digest(),
            )
            taken = 0
            for name in candidates:
                oid = pages[name]["candidate_image_oids"]
                if oid not in used:
                    expected.append(name)
                    used.add(oid)
                    taken += 1
                    if taken == 12:
                        break
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), 24)
        self.assertEqual(len({pages[name]["candidate_image_oids"] for name in actual}), 24)
        self.assertNotIn("not_runtime", actual)
        self.assertNotIn("multi", actual)

    def test_foil_excludes_whole_quire_including_unavailable_part_exposures(self):
        pages = {
            "target": page("target", 1, "true"),
            "part_without_runtime": page("part_without_runtime", 1, "shared", "part"),
            "foreign": page("foreign", 2, "shared"),
            "same_quire": page("same_quire", 1, "same"),
            "eligible": page("eligible", 3, "eligible"),
        }
        canvases = {oid: canvas(oid, 1000, 1000)
                    for oid in ("true", "shared", "part", "same")}
        canvases["eligible"] = canvas("eligible", 1100, 1000)
        self.assertEqual(foldout.select_foil("target", pages, canvases), "eligible")
        del pages["eligible"]
        with self.assertRaisesRegex(ValueError, "no eligible"):
            foldout.select_foil("target", pages, canvases)

    def test_foil_mean_log_shape_deduplication_and_hash_tie(self):
        pages = {
            "target": page("target", 1, "a", "b"),
            "a_foreign": page("a_foreign", 9, "a"),
            "near_a": page("near_a", 2, "near_a"),
            "tie1": page("tie1", 2, "tie1"),
            "tie2": page("tie2", 3, "tie2"),
            "duplicate": page("duplicate", 4, "tie1"),
        }
        canvases = {
            "a": canvas("a", 1000, 1000), "b": canvas("b", 4000, 1000),
            "near_a": canvas("near_a", 1100, 1000),
            "tie1": canvas("tie1", 2000, 1000), "tie2": canvas("tie2", 2000, 1000),
        }
        expected = min(("tie1", "tie2"), key=lambda oid:
                       hashlib.sha256(f"foldout-foil-v1/target/{oid}".encode()).digest())
        self.assertEqual(foldout.select_foil("target", pages, canvases), expected)
        _, targets, plan = foldout.make_plan(pages, canvases, {"target"})
        self.assertEqual(targets, ["target"])
        self.assertEqual([row["image_oid"] for row in plan], ["a", "b", expected])
        self.assertEqual(plan[-1]["foil_log_aspect_distance"], 0)


@unittest.skipIf(IMAGE_DEPENDENCY_ERROR, IMAGE_DEPENDENCY_ERROR)
class GeometryTests(unittest.TestCase):
    def test_positive_denominator_geometry_and_labels_do_not_change_matching(self):
        source = boxes(3) + [
            ["unread-label", 400, 400, 10, 10],
            [None, 500, 500, 10, 10],
            [False, 550, 550, 10, 10],
            [0, 0, 0, 0, 20], [0, 0, 0, -10, -10],
            [0, 0, 0, "bad", 10], [0, 0], [0, 0, 0, float("nan"), 1],
        ]
        row, words = foldout.evaluate_registration(registration(), source, canvas())
        self.assertEqual(row["positive_area_boxes"], 6)
        self.assertEqual(row["nonpositive_area_boxes"], 2)
        self.assertEqual(row["invalid_geometry_boxes"], 3)
        self.assertEqual(row["supported_boxes"], 3)
        self.assertTrue(row["qualifies"])
        self.assertEqual(sum(row["box_status_counts"].values()), len(source))
        self.assertEqual([word["viewer_index"] for word in words], [0, 1, 2])
        self.assertEqual(row["median_error"], 0.0)
        source.append([0, 550, 600, 10, 10])
        row, _ = foldout.evaluate_registration(registration(), source, canvas())
        self.assertFalse(row["qualifies"])
        self.assertIn("less_than_half_positive_area_boxes_supported", row["rejection_reasons"])

    def test_four_corners_frame_and_exact_local_checkpoint_boundaries(self):
        source = [[0, 100, 100, 10, 10], [1, -1, 100, 10, 10], [2, 630, 100, 10, 10]]
        row, words = foldout.evaluate_registration(
            registration(checkpoints=[[180, 105], [105, 180]]), source, canvas("a", 1272, 1800))
        self.assertEqual(row["supported_boxes"], 1)
        self.assertEqual(row["out_of_frame_boxes"], 2)
        self.assertEqual(words[0]["native_corners"], ((200, 200), (220, 200), (220, 220), (200, 220)))
        row, _ = foldout.evaluate_registration(
            registration(checkpoints=[[180.0001, 105], [105, 180]]), source, canvas())
        self.assertEqual(row["supported_boxes"], 0)
        self.assertEqual(row["insufficient_local_support_boxes"], 1)

    def test_zero_missing_and_failed_registration_are_distinct(self):
        zero, _ = foldout.evaluate_registration(registration(checkpoints=[]), boxes(), canvas())
        empty, _ = foldout.evaluate_registration(registration(), [], canvas())
        missing, _ = foldout.evaluate_registration(registration(), None, canvas())
        rejected, _ = foldout.evaluate_registration(
            dict(status="geometry_check_failed", median_error=0.0, p90_error=5.0), boxes(), canvas())
        self.assertEqual(zero["supported_boxes"], 0)
        self.assertEqual(zero["support_fraction"], 0)
        self.assertEqual(empty["positive_area_boxes"], 0)
        self.assertIsNone(empty["support_fraction"])
        self.assertIsNone(missing["positive_area_boxes"])
        self.assertIsNone(missing["qualifies"])
        self.assertEqual(rejected["positive_area_boxes"], 6)
        self.assertIsNone(rejected["supported_boxes"])
        self.assertIsNone(rejected["reciprocal_matches"])
        self.assertEqual(rejected["median_error"], 0)
        self.assertEqual(rejected["p90_error"], 5)
        self.assertFalse(rejected["qualifies"])
        self.assertEqual(rejected["rejection_reasons"], ["geometry_check_failed"])

    def test_failed_fits_are_called_once_without_parameter_changes(self):
        import gap_register

        view = np.zeros((900, 636), dtype=np.uint8)
        failures = ("not_enough_matches", "no_supported_affine_fit", "geometry_check_failed",
                    "unexpected_view_frame")
        with patch.object(gap_register, "register",
                          side_effect=[{"status": status} for status in failures]) as fit:
            rows = [foldout.compare(view, view, boxes(), canvas(str(index)))[0]
                    for index in range(len(failures))]
        self.assertEqual(fit.call_count, len(failures))
        self.assertEqual([row["registration_status"] for row in rows], list(failures))
        for call in fit.call_args_list:
            self.assertEqual(call.kwargs, {})
            self.assertEqual(len(call.args), 2)
        self.assertTrue(all(row["qualifies"] is False for row in rows))

    def test_known_bad_unrelated_photo_and_wrong_frame_challenge(self):
        view = np.random.default_rng(408).integers(0, 256, (900, 636), dtype=np.uint8)
        unrelated = np.random.default_rng(409).integers(0, 256, view.shape, dtype=np.uint8)
        good, _ = foldout.compare(view, view.copy(), boxes(), canvas())
        bad, _ = foldout.compare(view, unrelated, boxes(), canvas("foil"))
        wrong_frame, _ = foldout.compare(view[:899], view, boxes(), canvas())
        self.assertTrue(good["qualifies"])
        self.assertFalse(bad["qualifies"])
        self.assertNotEqual(bad["registration_status"], "ok")
        self.assertIsNone(bad["supported_boxes"])
        self.assertEqual(wrong_frame["registration_status"], "unexpected_view_frame")
        self.assertEqual(wrong_frame["view_height"], 899)
        self.assertEqual(wrong_frame["pdf_height"], 900)
        self.assertFalse(wrong_frame["qualifies"])


class GateTests(unittest.TestCase):
    def test_exact_support_thresholds_exhaustively(self):
        for denominator in range(30):
            for supported in range(denominator + 1):
                with self.subTest(denominator=denominator, supported=supported):
                    expected = supported >= 3 and supported >= (denominator + 1) // 2
                    self.assertEqual(foldout.qualifies(supported, denominator), expected)
        self.assertIsNone(foldout.qualifies(None, 6))
        self.assertIsNone(foldout.qualifies(0, None))
        self.assertFalse(foldout.qualifies(0, 0))
        with self.assertRaises(ValueError):
            foldout.qualifies(4, 3)

    def test_dependency_blocker_is_not_a_measured_zero_or_failed_fit(self):
        row = foldout.blocked_comparison(canvas(), "Missing dependency: cv2")
        self.assertIsNone(row["qualifies"])
        self.assertIsNone(row["source_records"])
        self.assertIsNone(row["positive_area_boxes"])
        self.assertIsNone(row["supported_boxes"])
        self.assertIsNone(row["median_error"])
        self.assertEqual(row["comparison_status"], "blocked_dependency")
        self.assertEqual(row["registration_status"], "unavailable_backend")
        self.assertIn("cv2", row["detail"])

    def test_all_candidate_and_foil_combinations_no_best_of_two(self):
        for a, b, foil in itertools.product((False, True), repeat=3):
            for order in (("a", "b"), ("b", "a")):
                with self.subTest(a=a, b=b, foil=foil, order=order):
                    qualified = {"a": a, "b": b}
                    rows = [outcome("target", oid, qualified[oid]) for oid in order]
                    for row in rows:
                        row["candidate_image_oids"] = ";".join(order)
                        row["median_error"] = 0.1 if row["image_oid"] == "a" else 1.4
                        row["supported_boxes"] = 6 if row["image_oid"] == "a" and a else row["supported_boxes"]
                    rows.append(outcome("target", "z", foil, role="foil"))
                    panel, = foldout.panel_summary(rows, not foil)
                    expected = "foil_alarm" if foil else (
                        "multiple_supported" if a and b else "one_supported" if a or b else "zero_supported")
                    self.assertEqual(panel["classification"], expected)
                    self.assertEqual(panel["supported_exposures"],
                                     ";".join(oid for oid in order if qualified[oid]))
                    self.assertEqual(panel["quarantined"], foil)

    def test_overlapping_alternatives_count_union_not_duplicate_words(self):
        rows = [outcome("target", "a", True, indices=[0, 1, 2, 3]),
                outcome("target", "b", True, indices=[1, 2, 4]),
                outcome("target", "z", False, role="foil")]
        panel, = foldout.panel_summary(rows, True)
        self.assertEqual(panel["supported_word_occurrences"], 7)
        self.assertEqual(panel["distinct_supported_word_boxes"], 5)
        self.assertEqual(panel["boxes_in_multiple_supported_exposures"], 2)
        self.assertEqual(panel["classification"], "multiple_supported")

    def test_two_thirds_gate_is_exact_and_all_selected_controls_stay_in_denominator(self):
        passed = foldout.calibration(controls(successes=8))
        failed = foldout.calibration(controls(successes=7))
        self.assertTrue(passed["passed"])
        self.assertEqual(passed["shape_classes"]["landscape"]["qualifying_known_candidates"], 6)
        self.assertEqual(passed["shape_classes"]["other"]["qualifying_known_candidates"], 2)
        self.assertFalse(failed["passed"])
        self.assertEqual(failed["selected_controls"], 12)
        self.assertIn("known_candidates_below_two_thirds", failed["blockers"])
        self.assertEqual(passed["reused_foil_oids"], {"z": 12})

    def test_shape_representation_empty_missing_and_foil_failures(self):
        self.assertTrue(foldout.calibration(controls(4, 4))["passed"])
        self.assertIn("fewer_than_four_landscape_controls",
                      foldout.calibration(controls(3, 12))["blockers"])
        self.assertIn("fewer_than_four_other_controls",
                      foldout.calibration(controls(12, 3))["blockers"])
        self.assertFalse(foldout.calibration([])["passed"])
        for cohort in ("control", "target"):
            for qualified in (True, None):
                with self.subTest(cohort=cohort, qualified=qualified):
                    rows = controls()
                    if cohort == "control":
                        rows[1]["qualifies"] = qualified
                    else:
                        rows.append(outcome("target", "bad-foil", qualified, role="foil", cohort=cohort))
                    result = foldout.calibration(rows)
                    self.assertFalse(result["passed"])
                    self.assertIn("foil_alarm" if qualified else "unassessed_comparisons", result["blockers"])

    def test_known_bad_qualifying_foil_quarantines_and_blocks_all_supplements(self):
        rows = controls() + [
            outcome("target", "a", True), outcome("target", "b", True),
            outcome("target", "z", True, role="foil"),
        ]
        result = foldout.calibration(rows)
        panels = foldout.panel_summary(rows, result["passed"])
        self.assertFalse(result["passed"])
        self.assertEqual(panels[0]["classification"], "foil_alarm")
        self.assertEqual(panels[0]["supported_exposures"], "a;b")
        self.assertEqual(panels[0]["evidence_status"], "quarantined")
        self.assertEqual(foldout.candidate_polygons(result["passed"], panels, {}), [])

    def test_missing_duplicate_and_candidate_as_foil_comparisons_fail_calibration(self):
        for mutation in ("missing_foil", "duplicate_candidate", "candidate_as_foil"):
            with self.subTest(mutation=mutation):
                rows = controls()
                if mutation == "missing_foil":
                    del rows[1]
                elif mutation == "duplicate_candidate":
                    rows.append(dict(rows[0]))
                else:
                    rows[1]["image_oid"] = rows[0]["image_oid"]
                result = foldout.calibration(rows)
                self.assertFalse(result["passed"])
                self.assertIn("incomplete_comparison_sets", result["blockers"])

    def test_failed_calibration_keeps_evidence_but_no_polygons(self):
        rows = controls(successes=0) + [
            outcome("target", "a", True), outcome("target", "b", False),
            outcome("target", "z", False, role="foil"),
        ]
        result = foldout.calibration(rows)
        panels = foldout.panel_summary(rows, result["passed"])
        self.assertEqual(panels[0]["supported_exposures"], "a")
        self.assertEqual(panels[0]["evidence_status"], "diagnostic_only")
        self.assertEqual(panels[0]["supplement"], "")
        self.assertEqual(foldout.candidate_polygons(result["passed"], panels, {}), [])

    def test_missing_candidate_not_claimed_as_measured_zero(self):
        rows = [outcome("target", "a", None), outcome("target", "b", False),
                outcome("target", "z", False, role="foil")]
        panel, = foldout.panel_summary(rows, False)
        self.assertEqual(panel["classification"], "incomplete_assessment")
        self.assertFalse(panel["assessment_complete"])
        self.assertEqual(panel["unassessed_image_oids"], "a")
        self.assertIsNone(panel["candidate_outcomes"]["a"]["supported_boxes"])
        self.assertEqual(panel["candidate_outcomes"]["b"]["supported_boxes"], 0)
        with self.assertRaises(ValueError):
            foldout.panel_summary(rows[1:], False)

    def test_only_actual_candidates_export_with_all_alternatives_explicit(self):
        rows = [outcome("target", "a", True), outcome("target", "b", True),
                outcome("target", "z", False, role="foil")]
        panels = foldout.panel_summary(rows, True)
        word = dict(viewer_index=7, local_checkpoints=2, native_corners=((1, 2), (3, 2), (3, 4), (1, 4)))
        accepted = {("target", oid): [word] for oid in ("a", "b", "z")}
        exported = foldout.candidate_polygons(True, panels, accepted)
        self.assertEqual([row["image_oid"] for row in exported], ["a", "b"])
        self.assertTrue(all(row["placement_status"] == "provisional_alternative" for row in exported))
        self.assertTrue(all(row["alternative_count"] == 2 and row["alternative_image_oids"] == "a;b"
                            for row in exported))
        self.assertEqual([row["viewer_index"] for row in exported], [7, 7])
        panels[0]["supported_exposures"] = "z"
        with self.assertRaisesRegex(ValueError, "non-candidate"):
            foldout.candidate_polygons(True, panels, accepted)

    def test_csv_zero_null_failed_frame_and_empty_supplement_are_persistent(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as directory:
            root = Path(directory)
            rows = [
                {"supported_boxes": 0, "median_error": 0.0, "registration_status": "ok", "qualifies": False},
                {"supported_boxes": None, "median_error": None,
                 "registration_status": "unexpected_view_frame", "qualifies": False},
            ]
            columns = ("supported_boxes", "median_error", "registration_status", "qualifies")
            foldout.write_csv(root / "comparisons.csv", columns, rows)
            with (root / "comparisons.csv").open() as stream:
                read = list(csv.DictReader(stream))
            self.assertEqual(read[0]["supported_boxes"], "0")
            self.assertEqual(read[0]["median_error"], "0.0")
            self.assertEqual(read[1]["supported_boxes"], "")
            self.assertEqual(read[1]["median_error"], "")
            self.assertEqual(read[1]["registration_status"], "unexpected_view_frame")
            self.assertEqual(read[1]["qualifies"], "0")
            self.assertEqual(foldout.write_supplement(root / "supplement", [], {}, None), [])
            self.assertFalse((root / "supplement").exists())
            self.assertEqual(json.loads(foldout.csv_value({"count": 0, "missing": None})),
                             {"count": 0, "missing": None})


if __name__ == "__main__":
    unittest.main()
