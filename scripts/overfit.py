#!/usr/bin/env python3
"""Fit the registered overfitting audit. Run from the directory containing input/."""

import argparse
import csv
import hashlib
import json
import logging
import math
import multiprocessing as mp
import os
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple, Optional

import numpy as np


SEED = 20261130
CORRECTED = bool(int(os.environ.get("OVERFIT_CORRECTED", "0")))  # post hoc search fix, see OVERFIT-PROTOCOL.md
LETTERS = b"abcdefghijklmnopqrstuvwxyz"
SPACE = 26
BOUND = bytes([SPACE])
PAD = bytes([27])
PREFIX = PAD * 3
JOIN = BOUND + PREFIX
TO_CODES = bytes.maketrans(LETTERS + b" \n", bytes(range(28)))
POWERS = np.array([27**3, 27**2, 27, 1], dtype=np.int32)
LINE = re.compile(rb"[a-z]+(?: [a-z]+)*")
TEXTS = ("VMS_A", "VMS_B", "LATIN_CONTROL_CIPHER", "NAIBBE", "GIBBERISH",
         "VMS_A_SHUFFLED")
INPUT_TEXTS = {"VMS_A", "VMS_B", "LATIN_CONTROL_PLAIN", "NAIBBE", "GIBBERISH"}
FAMILIES = ("F1", "F2", "F3", "F4")
KS = (1, 2, 4, 8, 16)
FIT_FIELDS = ("text", "family", "k", "draw", "n_free_params", "fit_hit", "heldout_hit",
              "fit_lm", "heldout_lm", "random_map_heldout_lm", "gain",
              "true_key_letter_share", "fit_pages", "heldout_pages")
SUMMARY_FIELDS = ("text", "family", "k", "n_draws", "n_hit_ratios", "hit_ratio_mean",
                  "hit_ratio_p2_5", "hit_ratio_p97_5", "gain_mean", "gain_p2_5",
                  "gain_p97_5")


def stream(*labels):
    payload = json.dumps([SEED, *labels], separators=(",", ":")).encode("ascii")
    return random.Random(int.from_bytes(hashlib.blake2b(payload, digest_size=16).digest(),
                                        "big"))


class Model(NamedTuple):
    log4: np.ndarray
    leading: float
    vocab: frozenset


def train_model(path):
    counts = [np.zeros((28,) * order, dtype=np.int64) for order in range(1, 5)]
    words = Counter()
    block = bytearray()

    def consume():
        # Symbol 27 separates padded lines; discard all n-grams containing it.
        symbols = np.frombuffer(block.translate(TO_CODES), dtype=np.uint8).astype(np.int32)
        ids = symbols
        for order, tally in enumerate(counts, 1):
            if order > 1:
                ids = ids[:-1] * 28 + symbols[order - 1:]
            tally.ravel()[:] += np.bincount(ids, minlength=tally.size)
        block.clear()

    with path.open("rb") as src:
        for line_no, raw in enumerate(src, 1):
            line = raw.rstrip(b"\r\n")
            if not line:
                continue
            if not LINE.fullmatch(line):
                raise ValueError(f"{path}:{line_no}: expected lowercase words with single spaces")
            words.update(line.split())
            block.extend(b"  " + line + b" \n")
            if len(block) >= 1 << 20:
                consume()
    if block:
        consume()
    vocab = frozenset(w.translate(TO_CODES) for w, c in words.items() if c >= 3)
    if not vocab:
        raise ValueError(f"{path}: no words with count >= 3; the F4 codebook is undefined")

    prob = 1.0 / 27  # Uniform order zero also gives unseen letters finite probability.
    for order, tally in enumerate(counts, 1):
        c = tally[(slice(27),) * order]
        total = c.sum(axis=-1, keepdims=True)
        mass = np.where(total == 0, 1.0, 0.75 * np.count_nonzero(c, axis=-1, keepdims=True))
        prob = (np.maximum(c - 0.75, 0.0) + mass * prob) / np.maximum(total, 1)
        if order == 3:
            leading = math.log2(prob[SPACE, SPACE, SPACE])
    if CORRECTED:
        # Post hoc fix (December 1, 2026): the term above is P(space | space space), a
        # constant of about -12.5 bits added to every word whatever the map. Drop it.
        leading = 0.0
    return Model(np.log2(prob), leading, vocab)


class Text(NamedTuple):
    alphabet: bytes
    pages: dict
    inverse: bytes


def load_texts(path):
    raw = {name: {} for name in INPUT_TEXTS}
    csv.field_size_limit(max(csv.field_size_limit(), 2**31 - 1))
    with path.open(encoding="utf-8", newline="") as src:
        reader = csv.DictReader(src, delimiter="\t")
        if not {"text_id", "page_id", "tokens"}.issubset(reader.fieldnames or ()):
            raise ValueError(f"{path}: expected text_id, page_id, tokens columns")
        for row in reader:
            name, pid = row["text_id"], row["page_id"]
            if name not in raw or not pid or pid in raw[name]:
                raise ValueError(f"{path}:{reader.line_num}: unknown text or missing/duplicate page ID")
            line = (row["tokens"] or "").encode("utf-8")
            if not LINE.fullmatch(line):
                raise ValueError(f"{path}:{reader.line_num}: expected a nonempty page of a-z words")
            raw[name][pid] = line.split()

    permutation = bytes(stream("cipher").sample(list(LETTERS), 26))
    enc = bytes.maketrans(LETTERS, permutation)
    inverse = bytes.maketrans(permutation, bytes(range(26)))
    raw["LATIN_CONTROL_CIPHER"] = {
        pid: [word.translate(enc) for word in words]
        for pid, words in raw.pop("LATIN_CONTROL_PLAIN").items()
    }
    shuffled = {}
    for pid, words in raw["VMS_A"].items():
        letters = bytearray(b"".join(words))
        stream("shuffle", pid).shuffle(letters)
        pos = 0
        rebuilt = []
        for word in words:
            end = pos + len(word)
            rebuilt.append(bytes(letters[pos:end]))
            pos = end
        shuffled[pid] = rebuilt
    raw["VMS_A_SHUFFLED"] = shuffled

    texts = {}
    for name in TEXTS:
        pages = raw.pop(name)
        freq = Counter(ch for words in pages.values() for word in words for ch in word)
        alphabet = bytes(sorted(freq, key=lambda ch: (-freq[ch], ch)))
        slots = bytes.maketrans(alphabet, bytes(range(len(alphabet))))
        texts[name] = Text(alphabet, {
            pid: Counter(w.translate(slots) for w in words) for pid, words in pages.items()
        }, alphabet.translate(inverse) if name == "LATIN_CONTROL_CIPHER" else b"")
    return texts


def word_counts(text, ids):
    counts = Counter()
    for pid in ids:
        counts.update(text.pages[pid])
    return counts


def family_words(counts, family, n):
    if family == "F3":
        medial = bytes.maketrans(bytes(range(n)), bytes(range(n, 2 * n)))
        final = bytes.maketrans(bytes(range(n)), bytes(range(2 * n, 3 * n)))
        return {
            (w if len(w) == 1 else w[:1] + w[1:-1].translate(medial) + w[-1:].translate(final)): c
            for w, c in counts.items()
        }
    if family == "F1" and n > 26:
        reduced = Counter()
        for word, c in counts.items():
            reduced[bytes(ch for ch in word if ch < 26)] += c
        return reduced
    return counts


def source_grams(words, weights):
    counts = Counter()
    for word, c in zip(words, weights.tolist()):
        padded = BOUND * 3 + word + BOUND
        for i in range(len(padded) - 3):
            counts[padded[i:i + 4]] += c
    grams = np.frombuffer(b"".join(counts), dtype=np.uint8).reshape(-1, 4)
    return grams, np.array(list(counts.values()), dtype=np.int64)


def incidence(rows, n):
    by_slot = [[] for _ in range(n)]
    for i, row in enumerate(rows):
        for slot in set(row):
            if slot < n:
                by_slot[slot].append(i)
    return [np.array(ids, dtype=np.intp) for ids in by_slot]


def affected(index, slots):
    if len(slots) == 1:
        return index[slots[0]]
    return np.union1d(index[slots[0]], index[slots[1]])


class Batch(NamedTuple):
    wi: np.ndarray
    words: tuple
    weights: np.ndarray
    li: np.ndarray
    grams: Optional[np.ndarray]
    gram_weights: Optional[np.ndarray]


class Parts(NamedTuple):
    hits: np.ndarray
    chars: Optional[np.ndarray]
    logs: np.ndarray


def decoded_lm(decoded, weights, model):
    # Three context spaces precede each word: two pads and its scored leading space.
    # PAD differs from BOUND so the windows crossing a type boundary can be masked.
    buf = np.frombuffer(PREFIX + JOIN.join(decoded) + BOUND, dtype=np.uint8)
    ends = np.flatnonzero(buf == SPACE)
    starts = np.empty_like(ends)
    starts[0] = 0
    starts[1:] = ends[:-1] + 1
    char = np.minimum(buf, SPACE).astype(np.int32)
    codes = ((char[:-3] * 27 + char[1:-2]) * 27 + char[2:-1]) * 27 + char[3:]
    logs = model.log4.reshape(-1)[codes]
    logs[buf[3:] == 27] = 0.0
    # Each reduceat starts at the window predicting the first surviving letter
    # (or the trailing space for an entirely deleted word).
    return ((ends - starts - 1) * weights,
            (np.add.reduceat(logs, starts) + model.leading) * weights)


class Sample:
    """Weighted distinct types; cache only the slices affected by a proposal."""

    def __init__(self, counts, family, n, model, fitting=False):
        self.family = family
        self.model = model
        counts = family_words(counts, family, n)
        self.tokens = sum(counts.values())
        self.words = tuple(sorted(counts))
        self.weights = np.array([counts[w] for w in self.words], dtype=np.int64)
        self.cache = {}
        self.fixed_chars = 0
        self.fixed_log = 0.0
        wi = np.arange(len(self.words))
        li = wi
        if family == "F1":
            n = min(n, 26)
            self.grams, self.gweights = source_grams(self.words, self.weights)
            li = np.arange(len(self.grams))
            self.fixed_chars = sum((len(w) + 2) * counts[w] for w in self.words)
            self.fixed_log = self.tokens * model.leading
            if fitting:
                self.gindex = incidence(self.grams, n)
        if fitting:
            self.windex = incidence(self.words, n * (3 if family == "F3" else 1))
        self.full = self.batch(wi, li)

    def batch(self, wi, li):
        f1 = self.family == "F1"
        return Batch(wi, tuple(self.words[i] for i in wi), self.weights[wi], li,
                     self.grams[li] if f1 else None, self.gweights[li] if f1 else None)

    def changed(self, slots):
        if slots not in self.cache:
            wi = affected(self.windex, slots)
            li = affected(self.gindex, slots) if self.family == "F1" else wi
            self.cache[slots] = self.batch(wi, li) if wi.size else None
        return self.cache[slots]

    def parts(self, key, batch):
        table = bytes(key).ljust(256, BOUND)
        if self.family == "F1" or SPACE not in key:
            decoded = [w.translate(table) for w in batch.words]
        else:
            decoded = [w.translate(table).replace(BOUND, b"") for w in batch.words]
        hits = batch.weights * np.fromiter(map(self.model.vocab.__contains__, decoded),
                                           dtype=np.bool_, count=len(decoded))
        if self.family == "F1":
            targets = np.frombuffer(table, dtype=np.uint8)
            codes = targets[batch.grams] @ POWERS
            logs = self.model.log4.reshape(-1)[codes] * batch.gram_weights
            return Parts(hits, None, logs)
        chars, logs = decoded_lm(decoded, batch.weights, self.model)
        return Parts(hits, chars, logs)

    def totals(self, parts):
        return (int(parts.hits.sum()),
                self.fixed_chars if parts.chars is None else int(parts.chars.sum()),
                self.fixed_log + float(parts.logs.sum()))

    def metrics(self, key):
        hits, chars, logs = self.totals(self.parts(key, self.full))
        return hits / self.tokens, logs / chars


def random_key(family, n, rng):
    if family == "F1":
        # Unused targets are stored in the permutation tail, outside the source alphabet.
        return bytearray(rng.sample(range(26), 26))
    return bytearray(rng.randrange(27) for _ in range(n * (3 if family == "F3" else 1)))


def anneal(sample, n, moves, restarts, labels):
    best_score = -math.inf
    f1 = sample.family == "F1"
    active = min(n, 26)
    temperatures = (np.geomspace(0.05, 0.0005, moves) if CORRECTED
                    else np.linspace(1.0, 0.01, moves)).tolist()
    for restart in range(restarts):
        rng = stream("anneal", *labels, restart)
        key = random_key(sample.family, n, rng)
        state = sample.parts(key, sample.full)
        hits, chars, logs = sample.totals(state)
        score = logs / chars + 2.0 * hits / sample.tokens
        if score > best_score:
            best_score, best_key = score, bytes(key)
        for temperature in temperatures:
            if f1:
                a = rng.randrange(active)
                if active < 26 and (active == 1 or rng.random() < 0.5):
                    b = rng.randrange(active, 26)
                    slots = (a,)
                else:
                    b = rng.randrange(active - 1)
                    b += b >= a
                    slots = (min(a, b), max(a, b))
                key[a], key[b] = key[b], key[a]
            else:
                a = rng.randrange(len(key))
                old = key[a]
                key[a] = rng.randrange(27)
                if old == key[a]:
                    continue
                slots = (a,)
            batch = sample.changed(slots)
            if batch is None:
                continue  # This is an accepted neutral move on an unobserved fit slot.
            new = sample.parts(key, batch)
            h = hits + int(new.hits.sum() - state.hits[batch.wi].sum())
            c = chars
            if new.chars is not None:
                c += int(new.chars.sum() - state.chars[batch.wi].sum())
            p = logs + float(new.logs.sum() - state.logs[batch.li].sum())
            proposed = p / c + 2.0 * h / sample.tokens
            if proposed >= score or rng.random() < math.exp((proposed - score) / temperature):
                hits, chars, logs, score = h, c, p, proposed
                state.hits[batch.wi] = new.hits
                state.logs[batch.li] = new.logs
                if new.chars is not None:
                    state.chars[batch.wi] = new.chars
                if score > best_score:
                    best_score, best_key = score, bytes(key)
            elif f1:
                key[a], key[b] = key[b], key[a]
            else:
                key[a] = old
    return best_key


class Job(NamedTuple):
    text: str
    family: str
    k: int
    draw: int
    fit: tuple
    heldout: tuple


def make_jobs(texts, draws):
    for name in TEXTS:
        pages = sorted(texts[name].pages)
        for k in KS:
            if len(pages) < k + 20:
                logging.info("Skip %s k=%d: %d pages, need %d", name, k, len(pages), k + 20)
                continue
            for draw in range(1, draws + 1):
                split = stream("split", name, k, draw).sample(pages, k + 20)
                fit, heldout = tuple(split[:k]), tuple(split[k:])
                for family in FAMILIES:
                    yield Job(name, family, k, draw, fit, heldout)


def init_worker(texts, model, moves, restarts):
    global WORK
    WORK = texts, model, moves, restarts


def run_fit(job):
    texts, model, moves, restarts = WORK
    text = texts[job.text]
    n = len(text.alphabet)
    labels = job[:4]
    fit = word_counts(text, job.fit)
    held = word_counts(text, job.heldout)
    if job.family == "F4":
        hit = sum(c for w, c in held.items() if w in fit) / sum(held.values())
        fields = len(fit), 1.0, hit, "NA", "NA", "NA", "NA", ""
    else:
        training = Sample(fit, job.family, n, model, fitting=True)
        key = anneal(training, n, moves, restarts, labels)
        fit_hit, fit_lm = training.metrics(key)
        del training
        test = Sample(held, job.family, n, model)
        held_hit, held_lm = test.metrics(key)
        rng = stream("baseline", *labels)
        baseline = math.fsum(test.metrics(random_key(job.family, n, rng))[1]
                             for _ in range(20)) / 20
        share = ""
        if job.family == "F1" and job.text == "LATIN_CONTROL_CIPHER":
            share = sum(a == b for a, b in zip(key, text.inverse)) / n
        fields = (n * (3 if job.family == "F3" else 1), fit_hit, held_hit, fit_lm,
                  held_lm, baseline, held_lm - baseline, share)
    return dict(zip(FIT_FIELDS, (*labels, *fields, json.dumps(job.fit), json.dumps(job.heldout))))


def statistics(values):
    if not values:
        return ("NA",) * 3
    return (np.mean(values), *np.percentile(values, [2.5, 97.5]))


def write_summary(path, groups):
    with path.open("w", encoding="utf-8", newline="") as dst:
        writer = csv.writer(dst)
        writer.writerow(SUMMARY_FIELDS)
        for group, rows in groups.items():
            ratios = [r["heldout_hit"] / r["fit_hit"] for r in rows if r["fit_hit"] > 0]
            gains = [r["gain"] for r in rows if r["gain"] != "NA"]
            writer.writerow((*group, len(rows), len(ratios), *statistics(ratios), *statistics(gains)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="2 draws, 1 restart, 2,000 proposals")
    args = parser.parse_args()
    draws, moves, restarts = (2, 2000, 1) if args.quick else (10, 20000, 5)
    out = Path("out")
    out.mkdir(exist_ok=True)
    logging.basicConfig(filename=out / "run.log", filemode="w", level=logging.INFO,
                        format="%(asctime)s %(message)s")
    workers = max(1, (os.cpu_count() or 1) - 1)
    logging.info("seed=%d workers=%d draws=%d restarts=%d moves=%d", SEED, workers,
                 draws, restarts, moves)
    logging.info("F1-F3 use the same word-type approximation for fitting, evaluation and "
                 "baselines: two unscored context spaces, then score ' ' + decoded + ' '. "
                 "All-deleted tokens score both spaces and are non-hits. LM uses interpolated "
                 "absolute discounting (D=0.75) down to uniform order zero.")
    logging.info("Zero fit_hit: omit undefined ratios only; NA if none defined. "
                 "Intervals are linear empirical percentiles across draws.")
    model = train_model(Path("input/lm_corpus.txt"))
    texts = load_texts(Path("input/texts.tsv"))
    jobs = list(make_jobs(texts, draws))
    logging.info("Latin word types with count >= 3: %d; scheduled fits: %d", len(model.vocab),
                 len(jobs))
    groups = defaultdict(list)
    with (out / "fits.csv").open("w", encoding="utf-8", newline="") as dst:
        writer = csv.DictWriter(dst, fieldnames=FIT_FIELDS)
        writer.writeheader()
        if jobs:
            with mp.Pool(workers, initializer=init_worker,
                         initargs=(texts, model, moves, restarts)) as pool:
                for i, row in enumerate(pool.imap(run_fit, jobs, chunksize=1), 1):
                    writer.writerow(row)
                    dst.flush()
                    group = row["text"], row["family"], row["k"]
                    groups[group].append(row)
                    logging.info("%d/%d %s %s k=%d draw=%d", i, len(jobs), *group, row["draw"])
    write_summary(out / "summary.csv", groups)
    logging.info("Complete")


if __name__ == "__main__":
    main()
