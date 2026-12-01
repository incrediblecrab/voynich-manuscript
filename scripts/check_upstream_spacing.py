"""Run the peer package's coordinate-row pipeline on a local checkout, without plotting or bootstrapping."""

import argparse
import json
from collections import Counter
from pathlib import Path
import sys


def rank_auc(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["gap"], Counter())[row["label"]] += 1
    below = certain = twice_wins = 0
    for gap in sorted(groups):
        c, u = (groups[gap][label] for label in (".", ","))
        twice_wins += c * (2 * below + u)
        certain += c
        below += u
    return twice_wins / (2 * certain * below)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Trusted local lrozanova/voynich-units checkout; runs its Python module")
    args = parser.parse_args()
    root = args.checkout.resolve()
    sys.path.insert(0, str(root / "analysis"))
    import reproduce_headlines as author

    data = root / "data/voynich-units"
    lines, linebreaks = author.parse_boundary_corpus(data / "ZL3b.txt")
    _, scale = author.boundary_index(lines, linebreaks)
    rows, aligned, visual = author.coordinate_rows(data, scale)
    print(json.dumps({"aligned_tokens": aligned, "visual_tokens_in_compared_folios": visual, "boundaries": len(rows), "certain": sum(r['label'] == '.' for r in rows), "uncertain": sum(r['label'] == ',' for r in rows), "rank_auc_certain_over_uncertain": rank_auc(rows)}, sort_keys=True))


if __name__ == "__main__":
    main()
