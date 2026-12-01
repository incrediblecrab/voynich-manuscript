import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from scripts import gap_join


def viewer_words(*texts):
    return [
        gap_join.ViewerWord(text, index * 20, 0, 10, 20)
        for index, text in enumerate(texts)
    ]


def case(
    it="ab.cd.ef.gh",
    zl="abcd.ef.gh",
    it_offsets="2",
    zl_offsets="",
    page="f1r",
    locus="f1r.1,+P0",
):
    return {
        "ivtff_page": page,
        "locus": locus,
        "IT_payload": it,
        "ZL_payload": zl,
        "IT_only_after_letter_offsets": it_offsets,
        "ZL_only_after_letter_offsets": zl_offsets,
    }


class GapJoinTests(unittest.TestCase):
    def test_whole_line_allows_different_joins_and_preserves_page_indices(self):
        words = viewer_words("prefix", "a", "b", "cd", "efgh", "suffix")
        record = case(it="<%>ab.cd.ef.gh<$>", zl="abcd.ef.gh<$>")
        result, = gap_join.join_line([record], words)
        self.assertEqual(result.status, "ok")
        self.assertEqual((result.case_left, result.case_right), (2, 3))
        self.assertEqual(result.control_offset, 4)
        self.assertEqual((result.control_left, result.control_right), (3, 4))

    def test_dispute_inside_merged_box_is_excluded_in_both_directions(self):
        records = [
            case(),
            case(it="abcd.ef.gh", zl="ab.cd.ef.gh", it_offsets="", zl_offsets="2"),
        ]
        for record in records:
            with self.subTest(record=record):
                result, = gap_join.join_line([record], viewer_words("abcd", "ef", "gh"))
                self.assertEqual(result.status, "inside_viewer_box")
                self.assertIsNone(result.case_left)
                self.assertIsNone(result.case_right)
                self.assertIsNone(result.control_offset)

    def test_match_requires_entire_sequence_and_complete_consecutive_words(self):
        fixtures = [
            ("ab", "cd", "wrong"),
            ("xab", "cd", "ef", "gh"),
            ("ab", "cd", "ef", "ghx"),
            ("ab", "noise", "cd", "ef", "gh"),
            ("ab", "cd", "eg", "gh"),
        ]
        for texts in fixtures:
            with self.subTest(texts=texts):
                result, = gap_join.join_line([case()], viewer_words(*texts))
                self.assertEqual(result.status, "line_not_found")

    def test_empty_viewer_record_is_a_barrier_not_a_skipped_word(self):
        words = viewer_words("ab", "", "cd", "ef", "gh")
        result, = gap_join.join_line([case()], words)
        self.assertEqual(result.status, "line_not_found")
        words = viewer_words("", "ab", "cd", "ef", "gh")
        result, = gap_join.join_line([case()], words)
        self.assertEqual(result.status, "ok")
        self.assertEqual((result.case_left, result.case_right), (1, 2))

    def test_duplicate_line_is_ambiguous_even_if_one_copy_has_ineligible_boxes(self):
        words = viewer_words("ab", "cd", "ef", "gh", "ab", "cd", "ef", "gh")
        words[0] = gap_join.ViewerWord("ab", 0, 0, 0, 20)
        result, = gap_join.join_line([case()], words)
        self.assertEqual(result.status, "ambiguous_line_match")
        self.assertIsNone(result.case_left)

    def test_duplicate_line_with_different_word_joins_is_still_ambiguous(self):
        words = viewer_words("ab", "cd", "ef", "gh", "abcd", "efgh")
        result, = gap_join.join_line([case()], words)
        self.assertEqual(result.status, "ambiguous_line_match")

    def test_only_paragraph_tags_are_stripped(self):
        for marker in ("<note>", "?", " ", "[x]"):
            with self.subTest(marker=marker):
                record = case(it=marker + "ab.cd.ef.gh", zl=marker + "abcd.ef.gh")
                result, = gap_join.join_line([record], viewer_words("ab", "cd", "ef", "gh"))
                self.assertEqual(result.status, "unsupported_payload_characters")
        result, = gap_join.join_line(
            [case(zl="abcd.ex.gh")], viewer_words("ab", "cd", "ef", "gh")
        )
        self.assertEqual(result.status, "letter_sequence_mismatch")

    def test_lower_offset_wins_distance_tie_regardless_of_gap_width(self):
        words = viewer_words("a", "b", "c", "d", "e", "f")
        words[:4] = [
            gap_join.ViewerWord("a", 0, 0, 1, 20),
            gap_join.ViewerWord("b", 100, 0, 1, 20),
            gap_join.ViewerWord("c", 110, 0, 1, 20),
            gap_join.ViewerWord("d", 112, 0, 1, 20),
        ]
        words[4:] = [
            gap_join.ViewerWord("e", 130, 0, 1, 20),
            gap_join.ViewerWord("f", 150, 0, 1, 20),
        ]
        record = case(it="a.b.c.d.e.f", zl="a.bc.d.e.f")
        result, = gap_join.join_line([record], words)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.control_offset, 1)

    def test_controls_must_be_viewer_boundaries_with_eligible_geometry(self):
        record = case(it="ab.cd.ef.gh.ij", zl="abcd.ef.gh.ij")
        words = [
            gap_join.ViewerWord("ab", 0, 0, 10, 20),
            gap_join.ViewerWord("cd", 20, 0, 10, 20),
            gap_join.ViewerWord("efgh", 40, 50, 10, 20),
            gap_join.ViewerWord("ij", 60, 50, 10, 20),
        ]
        result, = gap_join.join_line([record], words)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.control_offset, 8)
        self.assertEqual((result.control_left, result.control_right), (2, 3))

        words = viewer_words("ab", "cd", "ef", "gh", "ij")
        words[2] = gap_join.ViewerWord("ef", 40, 0, 0, 20)
        result, = gap_join.join_line([record], words)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.control_offset, 8)
        self.assertEqual((result.control_left, result.control_right), (3, 4))

    def test_cases_require_two_positive_area_boxes(self):
        for index in (0, 1):
            for width, height in ((0, 20), (10, 0), (-10, -20)):
                with self.subTest(index=index, width=width, height=height):
                    words = viewer_words("ab", "cd", "ef", "gh")
                    original = words[index]
                    words[index] = gap_join.ViewerWord(
                        original.text, original.x, original.y, width, height
                    )
                    result, = gap_join.join_line([case()], words)
                    self.assertEqual(result.status, "case_nonpositive_box_area")
                    self.assertEqual((result.case_left, result.case_right), (0, 1))

    def test_cases_require_increasing_x_and_quarter_height_overlap(self):
        fixtures = [
            (0, 0, "case_nonincreasing_x"),
            (-1, 0, "case_nonincreasing_x"),
            (20, 16, "case_insufficient_vertical_overlap"),
            (20, 20, "case_insufficient_vertical_overlap"),
        ]
        for x, y, status in fixtures:
            with self.subTest(x=x, y=y):
                words = viewer_words("ab", "cd", "ef", "gh")
                words[1] = gap_join.ViewerWord("cd", x, y, 10, 20)
                result, = gap_join.join_line([case()], words)
                self.assertEqual(result.status, status)

    def test_exact_quarter_of_smaller_height_and_horizontal_overlap_are_allowed(self):
        words = [
            gap_join.ViewerWord("ab", 0, 0, 30, 80),
            gap_join.ViewerWord("cd", 20, 75, 10, 20),
            gap_join.ViewerWord("ef", 40, 75, 10, 20),
            gap_join.ViewerWord("gh", 60, 75, 10, 20),
        ]
        result, = gap_join.join_line([case()], words)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.control_offset, 4)

    def test_disputes_are_sorted_across_directions_and_controls_are_not_reused(self):
        record = case(it="ab.c.de.f.g", zl="abc.d.ef.g", it_offsets="5;2", zl_offsets="4")
        results = gap_join.join_line([record], viewer_words(*"abcdefg"))
        self.assertEqual([row.offset for row in results], [2, 4, 5])
        self.assertEqual([row.direction for row in results], ["IT_only", "ZL_only", "IT_only"])
        self.assertEqual([row.control_offset for row in results], [3, 6, None])
        self.assertEqual([row.status for row in results], ["ok", "ok", "no_unused_control"])
        self.assertEqual((results[2].case_left, results[2].case_right), (4, 5))

    def test_excluded_disputes_do_not_consume_controls(self):
        record = case(it="ab.c.de.f.g", zl="abc.d.ef.g", it_offsets="5;2", zl_offsets="4")
        results = gap_join.join_line([record], viewer_words("abc", "d", "e", "f", "g"))
        self.assertEqual([row.status for row in results], ["inside_viewer_box", "ok", "ok"])
        self.assertEqual([row.control_offset for row in results], [None, 3, 6])

    def test_controls_cannot_come_from_outside_the_matched_line(self):
        words = viewer_words("prefix", "ab", "cd", "suffix")
        record = case(it="ab.cd", zl="abcd")
        result, = gap_join.join_line([record], words)
        self.assertEqual(result.status, "no_eligible_control")
        self.assertEqual((result.case_left, result.case_right), (1, 2))
        self.assertIsNone(result.control_offset)

    def test_invalid_disputed_offsets_are_not_dropped(self):
        results = gap_join.join_line(
            [case(it_offsets="4;99;2;0")], viewer_words("ab", "cd", "ef", "gh")
        )
        self.assertEqual([row.offset for row in results], [0, 2, 4, 99])
        self.assertEqual(
            [row.status for row in results],
            ["offset_out_of_range", "ok", "offset_not_disputed", "offset_out_of_range"],
        )

    def test_conflicting_records_for_one_line_are_explicitly_excluded(self):
        results = gap_join.join_line(
            [case(), case(zl="abc.def.gh")], viewer_words("ab", "cd", "ef", "gh")
        )
        self.assertEqual(len(results), 2)
        self.assertEqual([row.status for row in results], ["conflicting_line_records"] * 2)

    def test_csv_runtime_integration_keeps_all_disputes_and_groups_repeated_lines(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            boxes = root / "boxes"
            boxes.mkdir()
            input_path = root / "cases.csv"
            output_path = root / "index" / "gap-joins.csv"
            texts = ["prefix", *"abcdefg"]
            vocabulary = [[text, 1, 1, ["f1r"]] for text in reversed(texts)]
            runtime = [
                vocabulary,
                [[len(texts) - 1 - i, i * 20, 0, 10, 20] for i in range(len(texts))],
            ]
            (boxes / "f1r.js").write_text(json.dumps(runtime), encoding="utf-8")
            (boxes / "f3r.js").write_text(
                json.dumps([[["ab"]], [[-1, 0, 0, 10, 20]]]), encoding="utf-8"
            )
            records = [
                case(it="ab.c.de.f.g", zl="abc.d.ef.g", it_offsets="5"),
                case(page="f2r", locus="f2r.1,+P0"),
                case(
                    it="<%>ab.c.de.f.g",
                    zl="abc.d.ef.g",
                    it_offsets="2",
                    zl_offsets="4",
                ),
                case(page="f3r", locus="f3r.1,+P0"),
            ]
            with input_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=gap_join.INPUT_FIELDS)
                writer.writeheader()
                writer.writerows(records)
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = gap_join.main(
                    [
                        "--input", str(input_path),
                        "--boxes-dir", str(boxes),
                        "--output", str(output_path),
                    ]
                )
            self.assertEqual(code, 0)
            with output_path.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                rows = list(reader)
                self.assertEqual(
                    reader.fieldnames,
                    [
                        "page", "locus", "offset", "direction", "status", "control_offset",
                        "case_left", "case_right", "control_left", "control_right",
                    ],
                )
            self.assertEqual(len(rows), 5)
            self.assertEqual(
                [row["status"] for row in rows],
                ["ok", "ok", "no_unused_control", "runtime_missing", "invalid_runtime"],
            )
            self.assertEqual([row["control_offset"] for row in rows], ["3", "6", "", "", ""])
            self.assertEqual((rows[0]["case_left"], rows[0]["case_right"]), ("2", "3"))
            self.assertIn("5 offsets, 2 ok, 3 excluded", stdout.getvalue())
            self.assertIn("f2r.js", stderr.getvalue())
            self.assertIn("invalid vocabulary index", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
