#!/usr/bin/env python3
"""Locate disputed EVA letter offsets in local public viewer word records.

Run from the checkout root. Offsets count letters before a boundary; box
references are zero-based indices into the page's unmodified viewer records.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Optional


DIRECTIONS = ("IT_only", "ZL_only")
INPUT_FIELDS = (
    "ivtff_page",
    "locus",
    "IT_payload",
    "ZL_payload",
    "IT_only_after_letter_offsets",
    "ZL_only_after_letter_offsets",
)


@dataclass(frozen=True)
class ViewerWord:
    text: str
    x: float
    y: float
    w: float
    h: float


@dataclass
class Result:
    page: str
    locus: str
    offset: int
    direction: str
    status: str = ""
    control_offset: Optional[int] = None
    case_left: Optional[int] = None
    case_right: Optional[int] = None
    control_left: Optional[int] = None
    control_right: Optional[int] = None


OUTPUT_FIELDS = tuple(field.name for field in fields(Result))


def read_runtime(path: Path) -> list[ViewerWord]:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if (
        not isinstance(data, list)
        or len(data) < 2
        or not isinstance(data[0], list)
        or not isinstance(data[1], list)
    ):
        raise ValueError("runtime must contain vocabulary and word-record arrays")
    vocabulary, boxes = data[:2]
    words = []
    for position, box in enumerate(boxes):
        if not isinstance(box, list) or len(box) != 5:
            raise ValueError(f"word record {position} is not [vocabIndex,x,y,w,h]")
        index = box[0]
        if type(index) is not int or not 0 <= index < len(vocabulary):
            raise ValueError(f"word record {position} has an invalid vocabulary index")
        entry = vocabulary[index]
        if not isinstance(entry, list) or not entry or not isinstance(entry[0], str):
            raise ValueError(f"word record {position} has no vocabulary text")
        if any(type(n) not in (int, float) or not math.isfinite(n) for n in box[1:]):
            raise ValueError(f"word record {position} has invalid coordinates")
        words.append(ViewerWord(entry[0], *box[1:]))
    return words


def strip_paragraph_tags(payload: str) -> str:
    return payload.replace("<%>", "").replace("<$>", "")


def letters_and_dots(payload: str) -> tuple[str, set[int]]:
    payload = strip_paragraph_tags(payload)
    dots = set()
    offset = 0
    for character in payload:
        if character == ".":
            dots.add(offset)
        else:
            offset += 1
    return payload.replace(".", ""), dots


def find_runs(sequence: str, words: list[ViewerWord]) -> list[tuple[int, int]]:
    """Return all exact complete-word runs, with exclusive end indices."""
    matches = []
    for start in range(len(words)):
        consumed = 0
        for end in range(start, len(words)):
            text = words[end].text
            if not text or not sequence.startswith(text, consumed):
                break
            consumed += len(text)
            if consumed == len(sequence):
                matches.append((start, end + 1))
                break
    return matches


def pair_problem(left: ViewerWord, right: ViewerWord) -> str:
    if left.w <= 0 or left.h <= 0 or right.w <= 0 or right.h <= 0:
        return "nonpositive_box_area"
    if right.x <= left.x:
        return "nonincreasing_x"
    overlap = min(left.y + left.h, right.y + right.h) - max(left.y, right.y)
    if overlap < 0.25 * min(left.h, right.h):
        return "insufficient_vertical_overlap"
    return ""


def exclude_all(results: list[Result], reason: str) -> list[Result]:
    for result in results:
        result.status = reason
    return results


def join_line(
    records: list[dict[str, str]],
    words: list[ViewerWord],
    runtime_status: str = "",
) -> list[Result]:
    results = []
    for record in records:
        for direction in DIRECTIONS:
            cell = record[f"{direction}_after_letter_offsets"]
            if not cell:
                continue
            for value in cell.split(";"):
                try:
                    offset = int(value)
                except ValueError as error:
                    raise ValueError(
                        f"{record['locus']}: invalid {direction} offset {value!r}"
                    ) from error
                results.append(
                    Result(record["ivtff_page"], record["locus"], offset, direction)
                )
    results.sort(key=lambda result: result.offset)
    if runtime_status:
        return exclude_all(results, runtime_status)

    payloads = {
        (strip_paragraph_tags(record["IT_payload"]), strip_paragraph_tags(record["ZL_payload"]))
        for record in records
    }
    if len(payloads) != 1:
        return exclude_all(results, "conflicting_line_records")
    it_payload, zl_payload = next(iter(payloads))
    it_letters, it_dots = letters_and_dots(it_payload)
    zl_letters, zl_dots = letters_and_dots(zl_payload)
    if not it_letters or not zl_letters:
        return exclude_all(results, "empty_line")
    if any(not "a" <= character <= "z" for character in it_letters + zl_letters):
        return exclude_all(results, "unsupported_payload_characters")
    if it_letters != zl_letters:
        return exclude_all(results, "letter_sequence_mismatch")

    matches = find_runs(it_letters, words)
    if not matches:
        return exclude_all(results, "line_not_found")
    if len(matches) != 1:
        return exclude_all(results, "ambiguous_line_match")

    start, stop = matches[0]
    boundaries = {}
    offset = 0
    for index in range(start, stop - 1):
        offset += len(words[index].text)
        boundaries[offset] = (index, index + 1)
    common_dots = it_dots & zl_dots
    controls = {
        offset: (left, right)
        for offset, (left, right) in boundaries.items()
        if offset in common_dots and not pair_problem(words[left], words[right])
    }
    disputed_dots = {"IT_only": it_dots - zl_dots, "ZL_only": zl_dots - it_dots}
    used_controls = set()
    for result in results:
        if not 0 < result.offset < len(it_letters):
            result.status = "offset_out_of_range"
            continue
        if result.offset not in disputed_dots[result.direction]:
            result.status = "offset_not_disputed"
            continue
        if result.offset not in boundaries:
            result.status = "inside_viewer_box"
            continue
        left, right = boundaries[result.offset]
        result.case_left, result.case_right = left, right
        problem = pair_problem(words[left], words[right])
        if problem:
            result.status = f"case_{problem}"
            continue
        available = controls.keys() - used_controls
        if not available:
            result.status = "no_unused_control" if controls else "no_eligible_control"
            continue
        control = min(available, key=lambda offset: (abs(offset - result.offset), offset))
        used_controls.add(control)
        result.control_offset = control
        result.control_left, result.control_right = controls[control]
        result.status = "ok"
    return results


def build_results(input_path: Path, boxes_dir: Path) -> list[Result]:
    lines = defaultdict(list)
    with input_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = set(INPUT_FIELDS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV is missing columns: {', '.join(sorted(missing))}")
        for record in reader:
            if None in record or any(record[field] is None for field in INPUT_FIELDS):
                raise ValueError(f"CSV record ending at line {reader.line_num} is malformed")
            lines[(record["ivtff_page"], record["locus"])].append(record)

    pages = {}
    results = []
    for (page, _locus), records in lines.items():
        if page not in pages:
            path = boxes_dir / f"{page}.js"
            try:
                pages[page] = (read_runtime(path), "")
            except FileNotFoundError as error:
                print(f"{path}: {error}", file=sys.stderr)
                pages[page] = ([], "runtime_missing")
            except OSError as error:
                print(f"{path}: {error}", file=sys.stderr)
                pages[page] = ([], "runtime_unreadable")
            except ValueError as error:
                print(f"{path}: {error}", file=sys.stderr)
                pages[page] = ([], "invalid_runtime")
        words, status = pages[page]
        results.extend(join_line(records, words, status))
    return results


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/index/boundary-cases.csv"))
    parser.add_argument("--boxes-dir", type=Path, default=Path("data/gap-study/boxes"))
    parser.add_argument("--output", type=Path, default=Path("data/index/gap-joins.csv"))
    args = parser.parse_args(argv)
    try:
        results = build_results(args.input, args.boxes_dir)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS)
            writer.writeheader()
            writer.writerows(asdict(result) for result in results)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"gap_join: {error}\n")

    counts = Counter(result.status for result in results)
    print(
        f"{args.output}: {len(results)} offsets, {counts['ok']} ok, "
        f"{len(results) - counts['ok']} excluded"
    )
    for status, count in sorted(counts.items()):
        print(f"  {status}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
