"""Pure G05 report utilities; no Django or model dependency."""
import hashlib
import json
import math
from statistics import median


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":"), default=str, allow_nan=False).encode()).hexdigest()


def latency(values):
    values = sorted(values)
    if not values or any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Expected nonempty finite nonnegative timings")
    return {"n": len(values), "min_ms": values[0], "median_ms": median(values),
            "p95_ms": values[math.ceil(len(values) * .95) - 1], "max_ms": values[-1]}


def reference_rows(raw, published):
    """Accept only a complete production journal matching the published retrieval pages."""
    records = [json.loads(line) for line in raw.splitlines()]
    if len(records) != 1001 or len(published) != 1000:
        raise ValueError("Expected a complete G05 reference")
    header, *rows = records
    if header.get("type") != "g05-quality-v1" or header.get("arm") != "default":
        raise ValueError("Wrong reference arm")
    for row, receipt in zip(rows, published, strict=True):
        if (any(row[k] != receipt[k] for k in ("id", "default", "button"))
                or row["ranking"] != "deep_context" or len(row["default_digest"]) != 64):
            raise ValueError("Reference differs from the published retrieval pages")
    return rows


def compare_quality(cases, baseline, candidate, published):
    """Require all 1000 cases, explicit deep path, and compare both live and published pages."""
    ids = [case["id"] for case in cases]
    if len(ids) != 1000 or len(set(ids)) != 1000:
        raise ValueError("Expected 1000 unique frozen cases")
    for rows in (baseline, candidate, published):
        if [row["id"] for row in rows] != ids:
            raise ValueError("Incomplete or misordered results")
        for row in rows:
            for name in ("default", "button"):
                page = row[name]
                if len(page) > 5 or len(page) != len(set(page)):
                    raise ValueError("Invalid top five")
    for rows in (baseline, candidate):
        if any(row["ranking"] != "deep_context" or not row["default_digest"] for row in rows):
            raise ValueError("Fallback or missing full default page")
    accept = {case["id"]: set(case["accept"]) for case in cases}
    no = {case["id"] for case in cases if case["kind"] == "no"}
    withheld = {key for key, targets in accept.items() if not targets}
    if len(no) != 19 or len(withheld) != 60 or no & withheld:
        raise ValueError("Unexpected frozen corpus groups")

    def metrics(rows):
        found = {row["id"] for row in rows if accept[row["id"]] & set(row["button"])}
        default = {row["id"] for row in rows if accept[row["id"]] & set(row["default"])}
        warned = {row["id"] for row in rows if row.get("evidence_status") == "insufficient"}
        if any(row.get("evidence_status") not in (None, "insufficient") or
               (row.get("evidence_status") and not row["button"]) for row in rows):
            raise ValueError("Invalid evidence status")
        return found, default, {"with_source": len(found), "answer_no": len(found & no),
                                "top1": sum(bool(accept[r["id"]] & set(r["button"][:1])) for r in rows),
                                "top3": sum(bool(accept[r["id"]] & set(r["button"][:3])) for r in rows),
                                "warned_withheld": len(warned & withheld),
                                "warned_available": len(warned - withheld),
                                "warned_found": len(warned & found), "warned_no": len(warned & no),
                                "withheld_shown": sum(bool(row["button"]) for row in rows if row["id"] in withheld),
                                "default_found": len(default), "default_lost": sorted(default - found)}

    old, _, historical = metrics(published)
    before, _, base = metrics(baseline)
    after, _, trial = metrics(candidate)
    if (historical["with_source"], historical["answer_no"], historical["withheld_shown"],
            historical["default_found"]) != (920, 19, 60, 392):
        raise ValueError("Published baseline differs from the approved reference")
    changed = [a["id"] for a, b in zip(baseline, candidate, strict=True)
               if a["default_digest"] != b["default_digest"] or a["default"] != b["default"]]
    historical_changed = [a["id"] for a, b in zip(published, candidate, strict=True) if a["default"] != b["default"]]
    top3_changes = sum(a["button"][:3] != b["button"][:3] for a, b in zip(baseline, candidate, strict=True))
    return {"cases": len(ids), "historical": historical, "baseline": base, "candidate": trial,
            "default_full_equal": len(ids) - len(changed), "default_changed_ids": changed,
            "changed_top3": top3_changes,
            "notice_check": (trial["warned_withheld"] > 0 and trial["warned_no"] == 0
                             and trial["withheld_shown"] == len(withheld)),
            "changed_sets": sum(set(a["button"]) != set(b["button"]) for a, b in zip(baseline, candidate, strict=True)),
            "published_default_top5_changed_ids": historical_changed,
            "gained_vs_live": sorted(after - before), "lost_vs_live": sorted(before - after),
            "gained_vs_published": sorted(after - old), "lost_vs_published": sorted(old - after),
            "quality_gate": not changed and not historical_changed and not trial["default_lost"]
                            and not (before - after) and trial["with_source"] >= 920
                            and trial["answer_no"] == 19 and not trial["warned_no"] and trial["withheld_shown"] <= 60}


def retrieval_fixture(fixture):
    """Only retrieval inputs enter child processes, never gold answers."""
    return {"items": fixture["items"], "urls": fixture["urls"],
            "cases": [{"id": case["id"], "query": case["query"], "filters": case.get("filters", {})}
                      for case in fixture["cases"]]}


def cold_summary(rows):
    """Aggregate first-request stages, retaining coverage when a stage is absent."""
    names = ("cold", "repeat", "different", "switch_owner", "after_edit", "after_delete")
    result = {name: latency([s["ms"] for row in rows for s in row["samples"] if s["name"] == name])
              for name in names}
    result["startup"] = latency([row["startup"]["ms"] for row in rows])
    result["peak_rss_bytes"] = max(s["after"]["peak_rss_bytes"] for row in rows for s in row["samples"])
    cold = [s["profile"]["stages"] for row in rows for s in row["samples"] if s["name"] == "cold"]
    stages = sorted({name for sample in cold for name in sample})
    result["cold_stages"] = {name: {
        "inclusive_ms": latency([sample[name]["inclusive_ns"] / 1e6 for sample in cold if name in sample]),
        "exclusive_ms": latency([sample[name]["exclusive_ns"] / 1e6 for sample in cold if name in sample]),
        "processes_with_stage": sum(name in sample for sample in cold), "processes": len(cold)}
        for name in stages}
    return result
