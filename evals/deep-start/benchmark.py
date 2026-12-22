"""G05 cold-process benchmark and optional full public-corpus A/B. No downloads."""
from time import perf_counter

START = perf_counter()

import argparse
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from dataclasses import asdict
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from protocol import compare_quality, digest, latency, cold_summary, reference_rows, retrieval_fixture

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FUSION = ROOT / "evals/vietnamese-journeys/public-fusion"
BACKEND = ROOT / "apps/backend"
sys.path[:0] = [str(FUSION), str(FUSION.parent), str(BACKEND)]
import offline_button as offline


def memory():
    """Process RSS and high-water mark, in bytes; never substitute zero for unavailable."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in
                ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                 "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        value = Counters()
        value.cb = ctypes.sizeof(value)
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        call = ctypes.windll.psapi.GetProcessMemoryInfo
        call.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if not call(kernel.GetCurrentProcess(), ctypes.byref(value), value.cb):
            raise OSError("Cannot measure Windows process memory")
        return {"rss_bytes": value.WorkingSetSize, "peak_rss_bytes": value.PeakWorkingSetSize}
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    rss = None
    if Path("/proc/self/status").exists():
        rss = int(next(line.split()[1] for line in Path("/proc/self/status").read_text().splitlines()
                       if line.startswith("VmRSS:"))) * 1024
    return {"rss_bytes": rss, "peak_rss_bytes": peak}


def synthetic(n):
    items = [{"id": f"note-{i:04d}", "title": f"Vườn cây thử nghiệm {i}",
              "note": f"Cây lan ở nhà kính số {i}. Nguồn nước và lịch chăm sóc cây.",
              "owner": "main"} for i in range(n)]
    items += [{"id": "foreign", "title": "Vườn cây riêng", "note": "Cây lan ở nhà kính riêng.", "owner": "other"}]
    cases = [{"id": "same", "query": "Cây lan ở nhà kính", "filters": {"owner": "main"}},
             {"id": "different", "query": "Lịch chăm sóc cây và nguồn nước", "filters": {"owner": "main"}},
             {"id": "switch", "query": "Cây lan ở nhà kính", "filters": {"owner": "other"}}]
    return {"items": items, "cases": cases, "urls": {}}


def install_trial(arm, encoder, reranking, profile):
    # Changes only this disposable process. Neither production settings nor model
    # pins change. A separate cache for each arm prevents cross-recipe reuse.
    if arm == "basic":
        original = encoder._BgeEncoder

        def build(files):
            # Delay the native import until the encoder would normally load.
            # Do not move any load cost to startup in the experimental arm.
            with profile.stage("candidate_runtime_import"):
                import onnxruntime as ort
            return original(files, graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_BASIC)

        encoder._BgeEncoder = build
    reranking._BgeReranker.__init__ = profile.timed("reranker_load")(reranking._BgeReranker.__init__)
    reranking._BgeReranker.scores = profile.timed("reranker_inference")(reranking._BgeReranker.scores)


def worker(config_path, out):
    cfg = offline.read(config_path)
    if os.environ.get("POSTGRES_HOST") != "127.0.0.1" or os.environ.get("POSTGRES_DB") != "kt_button_eval":
        raise RuntimeError("Expected isolated loopback database")
    db_port = int(os.environ["POSTGRES_PORT"])
    probe_ms = 0.0
    guard = "Python audit; loopback libpq only"
    if "KT_ISOLATED_DIR" in os.environ:
        probe_start = perf_counter()
        port = offline.appcontainer_network(Path(os.environ["KT_ISOLATED_DIR"]), db_port)
        os.environ["POSTGRES_PORT"] = str(port)
        probe_ms = (perf_counter() - probe_start) * 1000
        guard = "Windows AppContainer; zero capabilities; private PostgreSQL relay; Python audit"
    blocked = offline.set_network_guard("127.0.0.1", int(os.environ["POSTGRES_PORT"]))
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.db import connection, connections, transaction
    from django.utils import timezone as django_timezone
    from catalog.models import Item
    from scenario_matrix import seed_search_cases
    from search import deep_encoder, deep_start_profile as profile, reranking
    from search.services import SearchFilters, SearchService

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), host(inet_server_addr()), inet_server_port()")
            if cursor.fetchone() != ("kt_button_eval", "127.0.0.1", db_port):
                raise RuntimeError("Wrong disposable database")
        install_trial(cfg["arm"], deep_encoder, reranking, profile)
        fixture = offline.read(Path(cfg["fixture"]))
        mode = cfg["mode"]
        if mode == "seed":
            call_command("migrate", verbosity=0, interactive=False)
            if Item.objects.exists() or get_user_model().objects.exists():
                raise RuntimeError("Fixture must start with an empty database")
            fixed = datetime(2026, 1, 1, tzinfo=timezone.utc)
            with patch.object(django_timezone, "now", return_value=fixed), patch.object(
                    Item._meta.get_field("saved_at"), "_get_default", return_value=fixed):
                labels, scopes = seed_search_cases(fixture)
                offline.seed_links(labels, fixture["urls"])
            offline.write(Path(cfg["mapping"]), {
                "labels": {str(k): v for k, v in labels.items()},
                "scopes": {k: {**asdict(v), "exclude_item_id": str(v.exclude_item_id)
                               if v.exclude_item_id else None} for k, v in scopes.items()},
            })
            with connection.cursor() as cursor:
                cursor.execute("ANALYZE catalog_item")
                cursor.execute("ANALYZE catalog_source")
            offline.write(out, {"mode": mode})
            return

        # Mapping is a local temp artifact. No ORM or model inference is performed
        # before the measured startup boundary except the endpoint check above.
        mapping = offline.read(Path(cfg["mapping"]))
        from uuid import UUID
        labels = mapping["labels"]
        scopes = {key: SearchFilters(**{**val, "exclude_item_id": UUID(val["exclude_item_id"])
                   if val["exclude_item_id"] else None}) for key, val in mapping["scopes"].items()}
        service = SearchService()
        startup = {"ms": (perf_counter() - START) * 1000 - probe_ms, "isolation_setup_ms": probe_ms, **memory(),
                   "encoder_loaded": deep_encoder._model is not None,
                   "reranker_loaded": reranking._model is not None}
        if startup["encoder_loaded"] or startup["reranker_loaded"]:
            raise RuntimeError("Unintended startup preloading")
        owner_ids = {scope.owner_id for scope in scopes.values()}
        owner_items = {owner: set(str(pk) for pk in Item.objects.filter(
            owner_id=owner, deleted_at__isnull=True).values_list("pk", flat=True)) for owner in owner_ids}
        allowed = {key: owner_items[scope.owner_id] - ({str(scope.exclude_item_id)} if scope.exclude_item_id else set())
                   for key, scope in scopes.items()}
        samples = []

        def search(case, name, deep):
            key = case["id"]
            before = memory()
            with profile.capture() as trace:
                start = perf_counter()
                page = service.search(scopes[key], case["query"], limit=5 if deep else 25, other_sources=deep)
                ms = (perf_counter() - start) * 1000
            ids = [str(hit.item_id) for hit in page.hits]
            if len(ids) != len(set(ids)) or any(i not in labels for i in ids):
                raise RuntimeError("Unexpected result identity")
            if set(ids) - allowed[key]:
                raise RuntimeError("Owner or deletion scope violation")
            if deep and cfg["arm"] != "fallback" and page.ranking != "deep_context":
                raise RuntimeError("Real model run fell back")
            if deep and cfg["arm"] == "fallback" and page.ranking != "local_lexical":
                raise RuntimeError("Missing model did not use fallback")
            sample = {"name": name, "ms": ms, "ranking": page.ranking,
                      "before": before, "after": memory(), "profile": trace.report(),
                      "top5": [labels[i] for i in ids[:5]], "page_digest": digest(asdict(page))}
            if mode != "quality":
                samples.append(sample)
            return page, sample

        cases = fixture["cases"]
        if mode == "quality":
            journal = Path(cfg["journal"])
            rows = offline.read_journal(journal, cfg["header"])
            if [r["id"] for r in rows] != [c["id"] for c in cases[:len(rows)]]:
                raise ValueError("Checkpoint cases do not match the fixed corpus")
            resumed = len(rows)
            with journal.open("a", encoding="utf-8", newline="\n") as stream:
                if not journal.stat().st_size:
                    stream.write(offline.json_line(cfg["header"]))
                    stream.flush()
                for case in cases[resumed:]:
                    _, default = search(case, "default", False)
                    page, button = search(case, "button", True)
                    counts = button["profile"]["counts"]
                    row = {"id": case["id"], "default": default["top5"], "button": button["top5"],
                           "default_digest": default["page_digest"], "ranking": button["ranking"],
                           "default_ms": default["ms"], "button_ms": button["ms"],
                           "evidence_status": getattr(page, "evidence_status", None),
                           "fast_token_page": bool(counts.get("fast_token_page")),
                           "deep_pairs": counts.get("deep_pairs")}
                    if blocked:
                        raise RuntimeError("Unexpected Python network attempts")
                    stream.write(offline.json_line(row))
                    stream.flush()
                    rows.append(row)
                    if len(rows) == 1 or len(rows) % 10 == 0:
                        print(f"{cfg['arm']}: {len(rows)}/{len(cases)}", flush=True)
            result = {"rows": rows, "resumed": resumed, "latency": {
                name: latency([row[name] for row in rows]) for name in ("default_ms", "button_ms")
            }, "memory_end": memory()}
        else:
            same, different, foreign = cases
            _, default = search(same, "default_before", False)
            search(same, "cold", True)
            for _ in range(cfg["repeats"]):
                search(same, "repeat", True)
            search(different, "different", True)
            page, switched = search(foreign, "switch_owner", True)
            if not page.hits or switched["top5"] != ["foreign"]:
                raise RuntimeError("Owner switch missed its sole fixture")
            _, again = search(same, "default_after", False)
            if default["page_digest"] != again["page_digest"]:
                raise RuntimeError("Default page changed after deep search")
            if mode != "prepare":
                with transaction.atomic():
                    note = Item.objects.get(pk=next(pk for pk, label in labels.items() if label == "note-0000"))
                    note.title = "Nhà kính đã chuyển sang khu B"
                    note.note = "Nhà kính khu B, cây lan và lịch chăm sóc mới."
                    note.save(update_fields=["title", "note"])
                    edited_page, edited = search(same, "after_edit", True)
                    if any("Nguồn nước và lịch chăm sóc cây." in evidence.snippet
                           for hit in edited_page.hits if hit.item_id == note.pk for evidence in hit.evidence):
                        raise RuntimeError("Stale evidence after edit")
                    if cfg["arm"] != "fallback" and edited["profile"]["counts"].get("index_rebuilt_documents") != 1:
                        raise RuntimeError("Changed content was not reindexed exactly once")
                    note.deleted_at = django_timezone.now()
                    note.save(update_fields=["deleted_at"])
                    allowed["same"].remove(str(note.pk))
                    search(same, "after_delete", True)
                    transaction.set_rollback(True)
            result = {"samples": samples}
        if blocked:
            raise RuntimeError("Unexpected Python network attempts")
        offline.write(out, {**result, "startup": startup, "arm": cfg["arm"], "mode": mode,
                            "pid": os.getpid(), "network_guard": guard})
    finally:
        connections.close_all()


def run(args):
    if args.out.exists():
        raise ValueError("Use a new report path")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    base = {"app_commit": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
            "app_sha256": offline.backend_digest(BACKEND), "runner_sha256": offline.sha(Path(__file__)),
            "protocol_sha256": offline.sha(HERE / "protocol.py"),
            "platform": platform.platform(), "python": platform.python_version(), "cpu_count": os.cpu_count(),
            "os_page_cache": "not flushed; fresh process is not a cold filesystem cache"}
    if not args.fallback_only:
        from search.deep_assets import model_files, verify_model_files
        from search.prepare_bge import MODEL_FILES, matches_pin
        try:
            if not args.model_dir or not args.reranker_dir:
                raise ValueError("Both local model directories are required")
            verify_model_files(model_files(args.model_dir, None, None))
            if not all(matches_pin(args.reranker_dir / path, size, pin)
                       for path, (size, pin) in MODEL_FILES.items()):
                raise ValueError("Reranker missing or not pinned")
        except (OSError, ValueError):
            offline.write(args.out, {**base, "status": "NOT_RUN", "reason": "missing_or_invalid_pinned_models"})
            return 2
    if args.corpus:
        if args.fallback_only or not args.raw_dir:
            raise ValueError("Quality run requires both models and pinned public input files")
        from source_context import build
        corpus = offline.checked(args.corpus, offline.CORPUS_SHA)
        if len(corpus["cases"]) != 1000 or len(corpus["items"]) != 940:
            raise ValueError("Wrong frozen public corpus")
        context = build(corpus["items"], args.raw_dir)
        fixture = {"items": corpus["items"], "cases": corpus["cases"],
                   "urls": {row["id"]: row["source_url"] for row in context["rows"] if row["source_url"]}}
        if len(fixture["urls"]) != 658:
            raise ValueError("Public source mapping differs from reference")
        receipt = FUSION / "offline-button-1000.json.gz"
        with gzip.open(receipt, "rt", encoding="utf-8") as stream:
            historical = json.load(stream)
        if historical["corpus_sha256"] != offline.CORPUS_SHA:
            raise ValueError("Historical corpus digest differs")
        if args.reference_journal:
            base["reference_sha256"] = offline.sha(args.reference_journal)
            reference = reference_rows(args.reference_journal.read_bytes(), historical["rows"])
    else:
        fixture = synthetic(args.notes)
    with TemporaryDirectory(prefix="kt-g05-", dir=args.stage_dir) as temp, ExitStack() as stack:
        base_dir = Path(temp).resolve()
        work = base_dir / "guest"
        work.mkdir()
        isolated = None
        if os.name == "nt":
            from isolated_windows import isolated_runner
            base["isolation_sha256"] = offline.sha(HERE / "isolated_windows.py")
            base["lowbox_sha256"] = offline.sha(FUSION / "offline_button_lowbox.py")
            isolated = stack.enter_context(isolated_runner(work, args, base["app_sha256"]))
        payload, mapping = work / "fixture.json", work / "mapping.json"
        # Keep gold answer/accept lists with the parent scorer only.
        retrieval = retrieval_fixture(fixture)
        offline.write(payload, retrieval)
        base["fixture_sha256"] = digest(retrieval)
        dbdir = base_dir / "db"
        dbdir.mkdir()
        with offline.disposable_database(args.pg_bin, dbdir) as db:
            def child(arm, mode, cache, label):
                cfg, result = work / f"{label}.cfg.json", work / f"{label}.json"
                config = {"arm": arm, "mode": mode, "fixture": str(payload), "mapping": str(mapping),
                          "repeats": args.repeats}
                checkpoint = None
                if mode == "quality":
                    external = args.out.resolve().with_suffix(f".{arm}.jsonl")
                    header = {"experiment": digest(base), "arm": arm, "type": "g05-quality-v1"}
                    local = work / f"{arm}.jsonl" if isolated else external
                    if external.exists():
                        offline.read_journal(external, header)
                        if isolated:
                            shutil.copyfile(external, local)
                    config.update(journal=str(local), header=header)
                    if isolated:
                        checkpoint = (local, external)
                offline.write(cfg, config)
                env = {**offline.isolated_env(), **db, "DJANGO_SETTINGS_MODULE": "config.settings",
                       "DJANGO_SECRET_KEY": secrets.token_urlsafe(32), "SEARCH_QUOTE_EVIDENCE_ENABLED": "0",
                       "SEARCH_MEMORY_CANDIDATES": "0", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                       "HF_DATASETS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false", "PYTHONUTF8": "1",
                       "SEARCH_DEEP_MODEL_DIR": str(work / "absent-encoder") if arm == "fallback" else str(args.model_dir.resolve()),
                       "SEARCH_BGE_MODEL_DIR": str(work / "absent-reranker") if arm == "fallback" else str(args.reranker_dir.resolve()),
                       "SEARCH_DEEP_CACHE_DIR": str(cache)}
                print(f"Starting {label}", flush=True)
                start = perf_counter()
                if isolated:
                    isolated(env, cfg, result, arm, checkpoint)
                else:
                    subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(cfg), str(result)],
                                   cwd=ROOT, env=env, check=True, timeout=args.timeout)
                return {**offline.read(result), "process_wall_ms": (perf_counter() - start) * 1000, "label": label}
            child("fallback", "seed", work / "seed-cache", "seed")
            if args.corpus:
                arms = ("default",) if args.reference_journal else ("default", "basic")
                runs = [child(arm, "quality", work / arm, arm) for arm in arms]
                baseline = reference if args.reference_journal else runs[0]["rows"]
                comparison = compare_quality(fixture["cases"], baseline, runs[-1]["rows"], historical["rows"])
                if args.reference_journal:
                    comparison["quality_gate"] = (comparison["quality_gate"] and comparison["notice_check"]
                                                  and comparison["changed_top3"] == 0)
                report = {**base, "status": "MEASURED", "kind": "quality", "runs": runs, "comparison": comparison,
                          "corpus_sha256": offline.CORPUS_SHA, "published_receipt_sha256": offline.sha(receipt)}
            else:
                arms = ["fallback"] if args.fallback_only else ["default", "basic"]
                runs, prepare = [], []
                for arm in arms:
                    if arm != "fallback":
                        prepare.append(child(arm, "prepare", work / f"{arm}-template", f"{arm}-prepare"))
                for trial in range(args.processes):
                    for arm in (arms if trial % 2 == 0 else list(reversed(arms))):
                        for state in (("empty",) if arm == "fallback" else ("empty", "persisted")):
                            label = f"{arm}-{state}-{trial}"
                            cache = work / label
                            if state == "persisted":
                                shutil.copytree(work / f"{arm}-template", cache)
                            run_result = child(arm, "measure", cache, label)
                            run_result["cache_state"] = state
                            if arm != "fallback":
                                cold = next(s for s in run_result["samples"] if s["name"] == "cold")
                                counts = cold["profile"]["counts"]
                                expected = args.notes if state == "empty" else 0
                                if counts.get("index_rebuilt_documents") != expected:
                                    raise RuntimeError("Unexpected cold index state")
                            runs.append(run_result)
                if not args.fallback_only:
                    runs.append({**child("fallback", "measure", work / "missing", "missing-model"), "cache_state": "empty"})
                groups = {}
                for row in runs:
                    key = row["arm"] + "/" + row["cache_state"]
                    groups.setdefault(key, []).append(row)
                summary = {key: cold_summary(rows) for key, rows in groups.items()}
                delta = {}
                if not args.fallback_only:
                    for state in ("empty", "persisted"):
                        before, after = (summary[f"{arm}/{state}"] for arm in ("default", "basic"))
                        delta[state] = {metric: after[phase][field] - before[phase][field]
                                        for metric, phase, field in (
                                            ("cold_median_ms", "cold", "median_ms"),
                                            ("cold_p95_ms", "cold", "p95_ms"),
                                            ("startup_median_ms", "startup", "median_ms"),
                                            ("repeat_median_ms", "repeat", "median_ms"))}
                        delta[state]["peak_rss_bytes"] = after["peak_rss_bytes"] - before["peak_rss_bytes"]
                report = {**base, "status": "MEASURED", "kind": "fallback" if args.fallback_only else "synthetic",
                          "main_owner_notes": args.notes, "foreign_owner_notes": 1,
                          "processes_per_arm_state": args.processes,
                          "prepare": prepare, "runs": runs, "summary": summary, "basic_minus_default": delta}
    offline.write(args.out, report)
    return 0 if report.get("comparison", {}).get("quality_gate", True) else 1


def main():
    if sys.argv[1:2] == ["--worker"]:
        log = os.environ.get("KT_ISOLATED_WORKER_LOG")
        if log:
            with open(log, "w", encoding="utf-8", buffering=1) as stream, redirect_stdout(stream), redirect_stderr(stream):
                try:
                    worker(*map(Path, sys.argv[2:]))
                except Exception:
                    import traceback
                    traceback.print_exc()
                    return 1
        else:
            worker(*map(Path, sys.argv[2:]))
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pg-bin", "out", "model-dir", "reranker-dir", "stage-dir", "corpus", "raw-dir"):
        parser.add_argument("--" + name, type=Path, required=name in ("pg-bin", "out"))
    parser.add_argument("--reference-journal", type=Path,
                        help="Run production once against a previous, complete G05 default journal")
    parser.add_argument("--processes", type=int, default=3)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--notes", type=int, default=12)
    parser.add_argument("--timeout", type=int, default=14400)
    parser.add_argument("--fallback-only", action="store_true")
    args = parser.parse_args()
    if args.reference_journal and not args.corpus:
        parser.error("--reference-journal requires --corpus")
    if args.processes < 2 or args.repeats < 2 or args.notes < 2 or args.timeout < 1:
        parser.error("Require at least two processes, repeats and notes, and positive timeout")
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
