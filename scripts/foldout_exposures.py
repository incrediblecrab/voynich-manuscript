"""Run FOLDOUT-PROTOCOL.md offline, without selecting a best exposure."""

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from build_indexes import ROOT


SHAPES = ("landscape", "other")
BOX_STATUSES = (
    "accepted", "invalid_box", "nonpositive_area", "out_of_frame",
    "insufficient_local_support",
)
UNASSESSED = {"unavailable_view", "unavailable_photo", "unavailable_backend", "registration_error"}
OVERLAY_SAMPLE_SIZE = 6
COMPARISON_COLUMNS = (
    "cohort", "ivtff_page", "quire", "shape_class", "role",
    "candidate_image_oids", "image_oid", "image_pages", "image_quires",
    "canvas_url", "pdf_page", "native_width", "native_height",
    "foil_oid", "foil_source_pages", "foil_quires", "target_log_aspect",
    "foil_log_aspect_distance", "control_selection_sha256", "foil_tiebreak_sha256",
    "box_sha256", "view_sha256", "source_status", "source_records",
    "positive_area_boxes", "nonpositive_area_boxes", "invalid_geometry_boxes",
    "registration_status", "comparison_status", "qualifies", "rejection_reasons",
    "detail", "view_width", "view_height", "pdf_width", "pdf_height",
    "reciprocal_matches", "fit_candidates", "withheld", "fit_inliers",
    "median_error", "p90_error", "local_checkpoints",
    "evaluated_positive_area_boxes", "supported_boxes", "unsupported_positive_area_boxes",
    "support_fraction", "out_of_frame_boxes", "insufficient_local_support_boxes",
    "box_status_counts", "supported_viewer_indices", "registration",
)
PANEL_COLUMNS = (
    "ivtff_page", "quire", "candidate_image_oids", "foil_oid",
    "source_records", "positive_area_boxes", "candidate_comparisons",
    "supported_exposures", "supported_exposure_count", "classification",
    "foil_qualifies", "quarantined", "assessment_complete", "unassessed_image_oids",
    "candidate_outcomes", "supported_word_occurrences", "distinct_supported_word_boxes",
    "boxes_in_multiple_supported_exposures", "evidence_status", "supplement",
)
NATIVE_COLUMNS = tuple(f"native_{axis}{corner}" for corner in range(4) for axis in "xy")
POLYGON_COLUMNS = (
    "ivtff_page", "image_oid", "viewer_index", "local_checkpoints",
    "placement_status", "alternative_index", "alternative_count",
    "alternative_image_oids", *NATIVE_COLUMNS, "overlay",
)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def candidates(row):
    return row["candidate_image_oids"].split(";")


def log_aspect(canvas):
    width, height = int(canvas["width_px"]), int(canvas["height_px"])
    if min(width, height) <= 0:
        raise ValueError(f"{canvas['image_oid']}: nonpositive native dimensions")
    return math.log(width / height)


def shape_class(canvas):
    return "landscape" if int(canvas["width_px"]) / int(canvas["height_px"]) > 1.1 else "other"


def select_controls(pages, canvases, runtime_pages):
    selected, seen = [], set()
    eligible = [page for page in runtime_pages
                if page in pages and len(candidates(pages[page])) == 1]
    for shape in SHAPES:
        ordered = sorted(
            (page for page in eligible
             if shape_class(canvases[candidates(pages[page])[0]]) == shape),
            key=lambda page: digest("foldout-control-v1/" + page),
        )
        count = 0
        for page in ordered:
            oid = candidates(pages[page])[0]
            if oid not in seen:
                selected.append(page)
                seen.add(oid)
                count += 1
                if count == 12:
                    break
    return selected


def select_foil(page, pages, canvases):
    target = pages[page]
    target_oids = candidates(target)
    target_shape = math.fsum(log_aspect(canvases[oid]) for oid in target_oids) / len(target_oids)
    # Include multi-candidate/part exposures, even on pages without runtime sources.
    excluded = {oid for row in pages.values() if row["quire"] == target["quire"]
                for oid in candidates(row)}
    pool = {candidates(row)[0] for row in pages.values()
            if len(candidates(row)) == 1 and row["quire"] != target["quire"]}
    pool -= excluded | set(target_oids)
    if not pool:
        raise ValueError(f"{page}: no eligible different-quire foil")
    return min(pool, key=lambda oid: (
        abs(log_aspect(canvases[oid]) - target_shape),
        digest(f"foldout-foil-v1/{page}/{oid}"),
    ))


def make_plan(pages, canvases, runtime_pages):
    for page, row in pages.items():
        oids = candidates(row)
        if len(set(oids)) != len(oids) or any(oid not in canvases for oid in oids):
            raise ValueError(f"{page}: duplicate or unindexed candidate")
        for oid in oids:
            log_aspect(canvases[oid])
    controls = select_controls(pages, canvases, runtime_pages)
    targets = sorted(page for page in runtime_pages
                     if page in pages and len(candidates(pages[page])) > 1)
    image_pages = defaultdict(list)
    for page, row in pages.items():
        for oid in candidates(row):
            image_pages[oid].append(page)
    plan = []
    for cohort, selection in (("control", controls), ("target", targets)):
        for page in selection:
            source = pages[page]
            oids = candidates(source)
            foil = select_foil(page, pages, canvases)
            target_shape = math.fsum(log_aspect(canvases[oid]) for oid in oids) / len(oids)
            common = dict(
                cohort=cohort, ivtff_page=page, quire=source["quire"],
                shape_class="landscape" if target_shape > math.log(1.1) else "other",
                candidate_image_oids=";".join(oids), foil_oid=foil,
                foil_source_pages=";".join(sorted(
                    p for p in image_pages[foil] if len(candidates(pages[p])) == 1)),
                foil_quires=";".join(sorted({pages[p]["quire"] for p in image_pages[foil]})),
                target_log_aspect=target_shape,
                foil_log_aspect_distance=abs(log_aspect(canvases[foil]) - target_shape),
                control_selection_sha256=digest("foldout-control-v1/" + page) if cohort == "control" else "",
                foil_tiebreak_sha256=digest(f"foldout-foil-v1/{page}/{foil}"),
            )
            for role, oid in [*(("candidate", oid) for oid in oids), ("foil", foil)]:
                canvas = canvases[oid]
                plan.append(dict(
                    common, role=role, image_oid=oid,
                    image_pages=";".join(sorted(image_pages[oid])),
                    image_quires=";".join(sorted({pages[p]["quire"] for p in image_pages[oid]})),
                    canvas_url=canvas["canvas_url"], pdf_page=int(canvas["pdf_page"]),
                    native_width=int(canvas["width_px"]), native_height=int(canvas["height_px"]),
                ))
    return controls, targets, plan


def source_counts(boxes):
    if boxes is None:
        return dict.fromkeys(("source_records", "positive_area_boxes",
                              "nonpositive_area_boxes", "invalid_geometry_boxes"))
    from word_atlas import finite_numbers

    counts = Counter()
    for box in boxes:
        try:
            if not isinstance(box, list) or len(box) != 5:
                raise ValueError("expected a reference and four coordinates")
            _, _, width, height = finite_numbers(box[1:], 4)
        except ValueError:
            counts["invalid_geometry_boxes"] += 1
        else:
            counts["positive_area_boxes" if width > 0 and height > 0 else "nonpositive_area_boxes"] += 1
    return dict(source_records=len(boxes), **{
        key: counts[key] for key in ("positive_area_boxes", "nonpositive_area_boxes", "invalid_geometry_boxes")
    })


def qualifies(supported, positive):
    if supported is None or positive is None:
        return None
    if not 0 <= supported <= positive:
        raise ValueError("supported count must be between zero and the positive-area denominator")
    return supported >= 3 and 2 * supported >= positive


def evaluate_registration(reg, boxes, canvas, source_status="ok", source_detail=""):
    reg = dict(reg, canvas_oid=canvas["image_oid"])
    row = dict.fromkeys(COMPARISON_COLUMNS)
    row.update(source_counts(boxes))
    row.update(
        source_status=source_status if boxes is not None else (
            source_status if source_status != "ok" else "missing_box_source"),
        registration=reg, registration_status=reg["status"],
        comparison_status="unassessed", rejection_reasons=[],
        detail="; ".join(part for part in (source_detail, reg.get("detail", "")) if part),
    )
    for name in ("reciprocal_matches", "fit_candidates", "withheld", "fit_inliers",
                 "median_error", "p90_error"):
        row[name] = reg.get(name)
    for field, prefix in (("view_wh", "view"), ("pdf_wh", "pdf")):
        if field in reg:
            row[prefix + "_width"], row[prefix + "_height"] = reg[field]
    if boxes is None or reg["status"] in UNASSESSED:
        row["rejection_reasons"] = [row["source_status"]] if boxes is None else [reg["status"]]
        return row, []
    if reg["status"] != "ok":
        row.update(comparison_status="registration_rejected", qualifies=False,
                   rejection_reasons=[reg["status"]])
        return row, []
    from word_atlas import project_box, registration_problem

    problem = registration_problem(reg, canvas, [canvas["image_oid"]])
    if problem:
        row.update(comparison_status="invalid_registration", qualifies=False,
                   rejection_reasons=["invalid_registration"], detail=problem)
        return row, []
    counts = dict.fromkeys(BOX_STATUSES, 0)
    accepted = []
    for index, box in enumerate(boxes):
        rect = box[1:] if isinstance(box, list) and len(box) == 5 else None
        status, points, support = project_box(rect, reg, canvas)
        counts[status] += 1
        if status == "accepted":
            accepted.append(dict(viewer_index=index, native_corners=points, local_checkpoints=support))
    supported, positive = counts["accepted"], row["positive_area_boxes"]
    reasons = []
    if supported < 3:
        reasons.append("fewer_than_three_supported_boxes")
    if 2 * supported < positive:
        reasons.append("less_than_half_positive_area_boxes_supported")
    row.update(
        comparison_status="qualifying" if qualifies(supported, positive) else "below_support_threshold",
        qualifies=qualifies(supported, positive), rejection_reasons=reasons,
        local_checkpoints=len(reg["local_check_xy"]),
        evaluated_positive_area_boxes=positive, supported_boxes=supported,
        unsupported_positive_area_boxes=positive - supported,
        support_fraction=supported / positive if positive else None,
        out_of_frame_boxes=counts["out_of_frame"],
        insufficient_local_support_boxes=counts["insufficient_local_support"],
        box_status_counts=counts, supported_viewer_indices=[word["viewer_index"] for word in accepted],
    )
    return row, accepted


def compare(view, photo, boxes, canvas, source_status="ok", detail=""):
    import cv2
    import gap_register

    if view is None or photo is None:
        reg = {"status": "unavailable_view" if view is None else "unavailable_photo"}
        if view is not None:
            reg["view_wh"] = list(view.shape[::-1])
        if photo is not None:
            reg["pdf_wh"] = list(photo.shape[::-1])
    else:
        try:
            reg = gap_register.register(view, photo)
        except cv2.error as error:
            reg = {"status": "registration_error", "detail": str(error)}
    return evaluate_registration(reg, boxes, canvas, source_status, detail)


def blocked_comparison(canvas, problem):
    row = dict.fromkeys(COMPARISON_COLUMNS)
    row.update(source_counts(None))
    row.update(
        source_status="not_evaluated_dependency_unavailable",
        registration_status="unavailable_backend", comparison_status="blocked_dependency",
        qualifies=None, rejection_reasons=["missing_image_processing_dependency"],
        detail=problem,
        registration=dict(status="unavailable_backend", canvas_oid=canvas["image_oid"], detail=problem),
    )
    return row


def calibration(comparisons):
    known = [row for row in comparisons if row["cohort"] == "control" and row["role"] == "candidate"]
    foils = [row for row in comparisons if row["role"] == "foil"]
    shapes = {}
    blockers = []
    grouped = defaultdict(list)
    for row in comparisons:
        grouped[(row["cohort"], row["ivtff_page"])].append(row)
    incomplete = []
    for (cohort, page), rows in grouped.items():
        actual = [row for row in rows if row["role"] == "candidate"]
        negative = [row for row in rows if row["role"] == "foil"]
        expected = actual[0]["candidate_image_oids"].split(";") if actual else []
        if (not actual or len(negative) != 1
                or sorted(row["image_oid"] for row in actual) != sorted(expected)
                or any(row["image_oid"] in expected for row in negative)):
            incomplete.append(f"{cohort}/{page}")
    if incomplete:
        blockers.append("incomplete_comparison_sets")
    for shape in SHAPES:
        rows = [row for row in known if row["shape_class"] == shape]
        passed = sum(row["qualifies"] is True for row in rows)
        shapes[shape] = dict(
            selected=len(rows), qualifying_known_candidates=passed,
            known_candidate_fraction=passed / len(rows) if rows else None,
            unassessed_known_candidates=sum(row["qualifies"] is None for row in rows),
            qualifying_foils=sum(row["qualifies"] is True for row in foils
                                if row["cohort"] == "control" and row["shape_class"] == shape),
            registration_status_counts=dict(Counter(row["registration_status"] for row in rows)),
        )
        if len(rows) < 4:
            blockers.append(f"fewer_than_four_{shape}_controls")
    passed = sum(row["qualifies"] is True for row in known)
    if not known or 3 * passed < 2 * len(known):
        blockers.append("known_candidates_below_two_thirds")
    alarms = [f"{row['ivtff_page']}/{row['image_oid']}" for row in foils if row["qualifies"] is True]
    if alarms:
        blockers.append("foil_alarm")
    unassessed = [f"{row['ivtff_page']}/{row['image_oid']}"
                  for row in comparisons if row["qualifies"] is None]
    if unassessed:
        blockers.append("unassessed_comparisons")
    use = Counter(row["image_oid"] for row in foils)
    return dict(
        passed=not blockers, blockers=blockers, shape_classes=shapes,
        selected_controls=len(known), qualifying_known_candidates=passed,
        known_candidate_fraction=passed / len(known) if known else None,
        two_thirds_rule="3 * qualifying known candidates >= 2 * all selected controls",
        foil_alarms=alarms, unassessed_comparisons=unassessed, incomplete_comparison_sets=incomplete,
        foil_use_counts=dict(sorted(use.items())),
        reused_foil_oids={oid: count for oid, count in sorted(use.items()) if count > 1},
        foil_caution="Foils may be reused; trials are not independent error-rate estimates.",
    )


def panel_summary(comparisons, calibrated):
    grouped = defaultdict(list)
    for row in comparisons:
        if row["cohort"] == "target":
            grouped[row["ivtff_page"]].append(row)
    panels = []
    for page, rows in grouped.items():
        actual = [row for row in rows if row["role"] == "candidate"]
        foil, = [row for row in rows if row["role"] == "foil"]
        expected = actual[0]["candidate_image_oids"].split(";")
        if [row["image_oid"] for row in actual] != expected or foil["image_oid"] in expected:
            raise ValueError(f"{page}: incomplete, reordered, duplicate, or candidate-as-foil comparison set")
        supported = [row for row in actual if row["qualifies"] is True]
        alarm = foil["qualifies"] is True
        unassessed = [row["image_oid"] for row in rows if row["qualifies"] is None]
        classification = ("foil_alarm" if alarm else "incomplete_assessment" if unassessed
                          else "zero_supported" if not supported else "one_supported" if len(supported) == 1
                          else "multiple_supported")
        occurrences = Counter(index for row in supported for index in row["supported_viewer_indices"])
        panels.append(dict(
            ivtff_page=page, quire=actual[0]["quire"],
            candidate_image_oids=";".join(expected), foil_oid=foil["image_oid"],
            source_records=actual[0]["source_records"],
            positive_area_boxes=actual[0]["positive_area_boxes"],
            candidate_comparisons=len(actual),
            supported_exposures=";".join(row["image_oid"] for row in supported),
            supported_exposure_count=len(supported), classification=classification,
            foil_qualifies=foil["qualifies"], quarantined=alarm,
            assessment_complete=not unassessed, unassessed_image_oids=";".join(unassessed),
            candidate_outcomes={row["image_oid"]: {
                key: row[key] for key in ("registration_status", "comparison_status", "qualifies",
                                         "positive_area_boxes", "supported_boxes")
            } for row in actual},
            supported_word_occurrences=sum(occurrences.values()),
            distinct_supported_word_boxes=len(occurrences),
            boxes_in_multiple_supported_exposures=sum(count > 1 for count in occurrences.values()),
            evidence_status="quarantined" if alarm else "diagnostic_only" if not calibrated
                            else "provisionally_supported" if supported else "no_supported_exposure",
            supplement="data/foldout-supplement/polygons.csv" if calibrated and supported and not alarm else "",
        ))
    return panels


def candidate_polygons(calibrated, panels, accepted):
    records = []
    if not calibrated:
        return records
    for panel in panels:
        if panel["quarantined"] or not panel["supported_exposures"]:
            continue
        alternatives = panel["supported_exposures"].split(";")
        if not set(alternatives) <= set(panel["candidate_image_oids"].split(";")):
            raise ValueError("supplement includes a non-candidate image")
        for position, oid in enumerate(alternatives, 1):
            page = panel["ivtff_page"]
            for word in accepted[(page, oid)]:
                record = dict(
                    ivtff_page=page, image_oid=oid, viewer_index=word["viewer_index"],
                    local_checkpoints=word["local_checkpoints"],
                    placement_status="provisional_alternative" if len(alternatives) > 1
                                     else "provisional_support_not_exclusive",
                    alternative_index=position, alternative_count=len(alternatives),
                    alternative_image_oids=";".join(alternatives),
                    overlay=f"overlays/{page}-{oid}.png",
                )
                record.update(zip(NATIVE_COLUMNS, (v for point in word["native_corners"] for v in point)))
                records.append(record)
    return records


def csv_value(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return value


def write_csv(path, columns, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows({key: csv_value(row.get(key)) for key in columns} for row in rows)


def write_supplement(output, records, canvases, photo_loader):
    if not records:
        return []
    from PIL import Image, ImageDraw

    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"refusing to replace existing supplement: {output}")
    (output / "overlays").mkdir(parents=True, exist_ok=True)
    write_csv(output / "polygons.csv", POLYGON_COLUMNS, records)
    grouped = defaultdict(list)
    for row in records:
        grouped[(row["ivtff_page"], row["image_oid"])].append(row)
    overlays = []
    for (page, oid), words in grouped.items():
        photo, problem = photo_loader(oid)
        if photo is None:
            raise ValueError(f"{page}/{oid}: overlay photograph unavailable: {problem}")
        native = int(canvases[oid]["width_px"]), int(canvases[oid]["height_px"])
        scale = min(1.0, 1600 / max(native), photo.shape[1] / native[0], photo.shape[0] / native[1])
        width, height = (max(1, round(value * scale)) for value in native)
        image = Image.new("RGB", (width, height + 40), "white")
        background = Image.fromarray(photo).convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
        image.paste(background, (0, 40))
        draw = ImageDraw.Draw(image)
        draw.text((6, 4), f"PROVISIONAL {page} / Yale {oid} / alternative "
                  f"{words[0]['alternative_index']} of {words[0]['alternative_count']}", fill="black")
        draw.text((6, 20), "Not exclusive; public boxes, not glyph boundaries or reading order.", fill="black")
        for word in words:
            points = [(word[f"native_x{i}"] * width / native[0],
                       word[f"native_y{i}"] * height / native[1] + 40) for i in range(4)]
            draw.line(points + points[:1], fill=(0, 160, 100), width=1)
        image.save(output / words[0]["overlay"])
        overlays.append(dict(
            ivtff_page=page, image_oid=oid,
            path="data/foldout-supplement/" + words[0]["overlay"],
            selection_sha256=digest(f"foldout-overlay-v1/{page}/{oid}"),
        ))
    return sorted(overlays, key=lambda row: row["selection_sha256"])[:OVERLAY_SAMPLE_SIZE]


def read_index(path, key):
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    indexed = {row[key]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"{path}: duplicate {key}")
    return indexed


def run(root=ROOT):
    root = Path(root)
    index = root / "data/index"
    study = root / "data/gap-study"
    pages = read_index(index / "pages.csv", "ivtff_page")
    canvases = read_index(index / "canvases.csv", "image_oid")
    runtime_pages = {path.stem for path in (study / "boxes").glob("*.js")}
    controls, targets, plan = make_plan(pages, canvases, runtime_pages)
    frozen_paths = [
        "FOLDOUT-PROTOCOL.md", "scripts/gap_register.py", "scripts/word_atlas.py",
        "scripts/build_indexes.py", "scripts/gap_assets.py",
        "data/index/pages.csv", "data/index/canvases.csv",
    ]
    frozen_hashes = {name: file_digest(root / name) for name in frozen_paths}
    pdf_path = root / "data/yale/ms408-facsimile.pdf"
    dependency_problem, snapshot = "", None
    try:
        import cv2
        import gap_register
        from gap_assets import SNAPSHOT
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
        from word_atlas import read_runtime
    except ModuleNotFoundError as error:
        dependency_problem = f"Missing dependency: {error.name}. No packages installed; no image fits attempted."
    else:
        snapshot = SNAPSHOT
    pdf, pdf_problem = None, dependency_problem
    if not dependency_problem:
        try:
            pdf = PdfReader(pdf_path)
        except (FileNotFoundError, PdfReadError) as error:
            pdf_problem = str(error)

    @lru_cache(maxsize=8)
    def photo_loader(oid):
        if pdf is None:
            return None, pdf_problem
        try:
            return gap_register.yale_pixels(pdf, canvases[oid]), ""
        except (ValueError, IndexError, PdfReadError) as error:
            return None, str(error)

    @lru_cache(maxsize=1)
    def source_loader(page):
        box_path, view_path = study / "boxes" / f"{page}.js", study / "views" / f"{page}.jpg"
        status, problems = "ok", []
        try:
            _, boxes = read_runtime(box_path)
        except (FileNotFoundError, ValueError) as error:
            boxes = None
            status = "missing_box_source" if isinstance(error, FileNotFoundError) else "invalid_box_source"
            problems.append(str(error))
        view = cv2.imread(str(view_path), cv2.IMREAD_GRAYSCALE) if view_path.is_file() else None
        if view is None:
            problems.append(f"missing or undecodable viewer image: {view_path}")
        hashes = dict(
            box_sha256=file_digest(box_path) if box_path.is_file() else None,
            view_sha256=file_digest(view_path) if view_path.is_file() else None,
        )
        return boxes, view, status, problems, hashes

    comparisons, accepted = [], {}
    for number, planned in enumerate(plan, 1):
        page, oid = planned["ivtff_page"], planned["image_oid"]
        if dependency_problem:
            evidence, words = blocked_comparison(canvases[oid], dependency_problem), []
            hashes = {
                key: file_digest(path) if path.is_file() else None
                for key, path in (
                    ("box_sha256", study / "boxes" / f"{page}.js"),
                    ("view_sha256", study / "views" / f"{page}.jpg"),
                )
            }
        else:
            boxes, view, status, problems, hashes = source_loader(page)
            photo, photo_problem = photo_loader(oid)
            evidence, words = compare(view, photo, boxes, canvases[oid], status,
                                      "; ".join(part for part in [*problems, photo_problem] if part))
        evidence.update(planned)
        evidence.update(hashes)
        comparisons.append(evidence)
        if planned["cohort"] == "target" and planned["role"] == "candidate":
            accepted[(page, oid)] = words
        supported = evidence["supported_boxes"]
        print(f"{number}/{len(plan)} {page} {planned['role']} {oid}: "
              f"{evidence['registration_status']} / {evidence['comparison_status']} / "
              f"supported={supported if supported is not None else 'NA'} "
              f"positive={evidence['positive_area_boxes']}", flush=True)
    result = calibration(comparisons)
    if dependency_problem:
        result["blockers"].append(dependency_problem)
        result["passed"] = False
    if len(targets) != 19:
        result["blockers"].append(f"expected_19_runtime_targets_found_{len(targets)}")
        result["passed"] = False
    if any(file_digest(root / name) != value for name, value in frozen_hashes.items()):
        raise RuntimeError("frozen protocol, routines, or indexes changed during the run")
    panels = panel_summary(comparisons, result["passed"])
    polygons = candidate_polygons(result["passed"], panels, accepted)
    supplement = root / "data/foldout-supplement"
    if not result["passed"] and supplement.exists() and any(supplement.iterdir()):
        raise FileExistsError("failed calibration: existing supplement must not be mistaken for this run")
    sample = write_supplement(supplement, polygons, canvases, photo_loader)
    write_csv(index / "foldout-comparisons.csv", COMPARISON_COLUMNS, comparisons)
    write_csv(index / "foldout-panels.csv", PANEL_COLUMNS, panels)
    result.update(
        protocol="FOLDOUT-PROTOCOL.md",
        status="blocked" if dependency_problem else "passed" if result["passed"] else "failed",
        box_snapshot=snapshot, frozen_inputs_sha256=frozen_hashes,
        yale_pdf_sha256=file_digest(pdf_path) if pdf_path.is_file() else None,
        runtime_source_pages=len(runtime_pages),
        runtime_inventory_sha256=digest("\n".join(sorted(runtime_pages))),
        unindexed_runtime_pages=sorted(runtime_pages - pages.keys()),
        indexed_pages_without_runtime=sorted(pages.keys() - runtime_pages),
        controls=controls, targets=targets,
        expected_target_panels=19, target_panels=len(panels),
        comparisons=len(comparisons), planned_comparisons=len(plan),
        candidate_comparisons=sum(row["role"] == "candidate" for row in comparisons),
        foil_comparisons=sum(row["role"] == "foil" for row in comparisons),
        registration_attempts=sum(row["registration_status"] not in {
            "unavailable_view", "unavailable_photo", "unavailable_backend"}
                                  for row in comparisons),
        registration_status_counts=dict(Counter(row["registration_status"] for row in comparisons)),
        comparison_status_counts=dict(Counter(row["comparison_status"] for row in comparisons)),
        target_classifications=dict(Counter(row["classification"] for row in panels)),
        provisionally_supported_panels=sum(row["evidence_status"] == "provisionally_supported" for row in panels),
        supplemental_polygons=len(polygons),
        supplement="data/foldout-supplement/polygons.csv" if polygons else None,
        visual_inspection=dict(
            status="not_performed" if sample else "not_applicable_no_supplement",
            visually_checked=False, sample_size=OVERLAY_SAMPLE_SIZE,
            selection_rule="ascending SHA-256 of foldout-overlay-v1/{page}/{OID}",
            sample=sample,
        ),
        missing_values="Blank CSV / JSON null means unmeasured or unavailable, never zero. "
                       "A rejected registration is nonqualifying but has no measured local-support count.",
        limits=[
            "Geometric support is diagnostic only unless calibration passes.",
            "One supported exposure does not establish absence from another; alternatives are not ranked.",
            "Distinct supported boxes are unioned by original viewer index, not summed across alternatives.",
            "No glyph-identity or original-reading-order claim; transcription labels do not enter matching.",
            "No previous atlas or gap-study outputs are changed; no failed fits are retried.",
        ],
    )
    (index / "foldout-calibration.json").write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({key: result[key] for key in (
        "status", "blockers", "selected_controls", "qualifying_known_candidates",
        "target_panels", "comparisons", "target_classifications", "supplemental_polygons",
    )}, sort_keys=True))
    return result


if __name__ == "__main__":
    raise SystemExit(2 if run()["status"] == "blocked" else 0)
