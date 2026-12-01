"""Audit literal IT/ZL paragraph-locus boundaries for later review.

Counts refer to P records, not reconstructed paragraphs. Only <%> and <$> are
removed before applying build_indexes.PLAIN_LINE to both payloads. Equality
also uses those tag-stripped payloads. Case payloads retain the input tags;
record padding is stripped by the existing read_edition parser.

Offsets count lowercase EVA letters, excluding dots and paragraph tags, and
name the one-based letter after which a dot occurs. Offset lists are ascending,
semicolon-separated, and empty when there are none. Rows follow ZL input order.
These are transcription-string comparisons, not glyph or linguistic judgments.
"""

from collections import Counter

import build_indexes


AUDIT_COLUMNS = (
    "ivtff_page",
    "ZL_P_loci",
    "shared_exact_P_loci",
    "retained_plain_P_loci",
    "exactly_equal_P_loci",
    "spacing_only_P_loci",
    "different_letters_P_loci",
    "IT_only_boundary_positions",
    "ZL_only_boundary_positions",
)
CASE_COLUMNS = (
    "ivtff_page",
    "locus",
    "IT_payload",
    "ZL_payload",
    "IT_only_after_letter_offsets",
    "ZL_only_after_letter_offsets",
)


def boundary_positions(plain_text):
    """Return dot positions in an already validated, tag-stripped payload."""
    positions = set()
    offset = 0
    for token in plain_text.split(".")[:-1]:
        offset += len(token)
        positions.add(offset)
    return positions


def compare_boundaries(zl_pages, zl, it):
    counts = {page: Counter() for page in zl_pages}
    cases = []
    for key, (page, kind, zl_payload) in zl.items():
        if kind != "P":
            continue
        count = counts[page]
        count["ZL_P_loci"] += 1
        if key not in it:
            continue
        count["shared_exact_P_loci"] += 1
        it_payload = it[key][2]
        it_text, zl_text = map(build_indexes.plain_payload, (it_payload, zl_payload))
        if None in (it_text, zl_text):
            continue
        count["retained_plain_P_loci"] += 1
        if it_text == zl_text:
            count["exactly_equal_P_loci"] += 1
        elif it_text.replace(".", "") != zl_text.replace(".", ""):
            count["different_letters_P_loci"] += 1
        else:
            count["spacing_only_P_loci"] += 1
            it_positions = boundary_positions(it_text)
            zl_positions = boundary_positions(zl_text)
            it_only = sorted(it_positions - zl_positions)
            zl_only = sorted(zl_positions - it_positions)
            count["IT_only_boundary_positions"] += len(it_only)
            count["ZL_only_boundary_positions"] += len(zl_only)
            cases.append((
                page, key, it_payload, zl_payload,
                ";".join(map(str, it_only)), ";".join(map(str, zl_only)),
            ))
    audit = [
        (page, *(counts[page][column] for column in AUDIT_COLUMNS[1:]))
        for page in zl_pages
    ]
    return audit, cases


def main():
    _, zl_pages, zl = build_indexes.read_edition(build_indexes.EDITIONS["ZL"])
    _, _, it = build_indexes.read_edition(build_indexes.EDITIONS["IT"])
    audit, cases = compare_boundaries(zl_pages, zl, it)
    build_indexes.OUT.mkdir(exist_ok=True)
    build_indexes.write_table("boundary-audit.csv", AUDIT_COLUMNS, audit)
    build_indexes.write_table("boundary-cases.csv", CASE_COLUMNS, cases)


if __name__ == "__main__":
    main()
