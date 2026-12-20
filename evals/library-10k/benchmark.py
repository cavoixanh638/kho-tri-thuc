"""G04 library and default-search benchmark against disposable PostgreSQL."""
import argparse
import hashlib
import json
import math
import os
import platform
import random
import statistics
import sys
import time
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

import django

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import connection, transaction
from django.db.models import QuerySet
from django.test import Client
from ninja.operation import Operation

import fixture
from catalog import api, explorer
from search.services import SearchFilters, SearchService

PAGE_SIZE = 100
API = "/api/v1/"


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def ms(start):
    return (time.perf_counter_ns() - start) / 1_000_000


class Recorder:
    def __init__(self):
        self.sql = []
        self.prefetch = 0.0
        self.summary = 0.0
        self.response = 0.0

    def execute(self, execute, sql, params, many, context):
        started = time.perf_counter_ns()
        try:
            return execute(sql, params, many, context)
        finally:
            self.sql.append((sql, params, ms(started)))

    def measure(self, action):
        def timed(method, field):
            def run(*args, **kwargs):
                started = time.perf_counter_ns()
                try:
                    return method(*args, **kwargs)
                finally:
                    setattr(self, field, getattr(self, field) + ms(started))
            return run

        with (
            connection.execute_wrapper(self.execute),
            patch.object(QuerySet, "_prefetch_related_objects",
                         timed(QuerySet._prefetch_related_objects, "prefetch")),
            patch.object(api, "summarize", timed(api.summarize, "summary")),
            patch.object(explorer, "summarize", timed(explorer.summarize, "summary")),
            patch.object(Operation, "_result_to_response",
                         timed(Operation._result_to_response, "response")),
        ):
            started = time.perf_counter_ns()
            value = action()
            elapsed = ms(started)
        return value, {
            "total_ms": elapsed,
            "sql_execute_ms": sum(row[2] for row in self.sql),
            "sql_count": len(self.sql),
            "prefetch_wall_ms": self.prefetch,
            "summary_wall_ms": self.summary,
            "response_wall_ms": self.response,
        }


def distribution(rows):
    measured = {}
    for metric in rows[0]:
        values = sorted(row[metric] for row in rows)
        measured[metric] = {
            "median": round(statistics.median(values), 3),
            "p95": round(values[math.ceil(0.95 * len(values)) - 1], 3),
        }
    return {"n": len(rows), **measured}


def explain(recorder):
    """Use observed query and params; store PostgreSQL plans without SQL literals."""
    candidates = [
        row for row in recorder.sql
        if row[0].lstrip().upper().startswith(("SELECT", "WITH"))
        and ("catalog_item" in row[0].lower() or 'catalog_topic' in row[0].lower())
    ]
    require(candidates, "missing catalog SQL for EXPLAIN")
    sql, params, _ = max(candidates, key=lambda row: row[2])
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")
        cursor.execute("SET LOCAL statement_timeout = '30s'")
        cursor.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, params)
        raw = cursor.fetchone()[0]
    result = (json.loads(raw) if isinstance(raw, str) else raw)[0]
    nodes = []

    def walk(plan, depth=0):
        nodes.append({
            "depth": depth, "type": plan["Node Type"],
            "relation": plan.get("Relation Name"), "index": plan.get("Index Name"),
            "subplan": plan.get("Subplan Name"),
            "estimate_rows": plan["Plan Rows"], "rows": plan["Actual Rows"],
            "loops": plan["Actual Loops"], "total_ms": plan["Actual Total Time"],
            "shared_hits": plan.get("Shared Hit Blocks", 0),
            "shared_reads": plan.get("Shared Read Blocks", 0),
            "temp_reads": plan.get("Temp Read Blocks", 0),
            "temp_writes": plan.get("Temp Written Blocks", 0),
        })
        for child in plan.get("Plans", []):
            walk(child, depth + 1)

    walk(result["Plan"])
    return {
        "sql_sha256": hashlib.sha256(sql.encode()).hexdigest(),
        "planning_ms": result["Planning Time"],
        "execution_ms": result["Execution Time"],
        "nodes": nodes,
    }


def read(client, endpoint, args):
    response = client.get(API + endpoint, args)
    require(response.status_code == 200, f"{endpoint}: {response.status_code} {args}")
    return response


def scenarios(data):
    roots = data["root"].pk
    home, shortcut = data["home"].pk, data["shortcut"].pk
    for name, filters in (
        ("library", {}),
        ("library_tree", {"node_id": roots}),
        ("library_favorite", {"favorite": "true"}),
        ("library_unfiled", {"unfiled": "true"}),
        ("library_unclassified", {"unclassified": "true"}),
        ("library_deleted", {"deleted": "true"}),
    ):
        yield name, "items", filters, (), data["library_scopes"][name]
    for name, filters, folders, notes in (
        ("explorer_folders", {"folder_id": roots}, data["active_folders"], ()),
        ("explorer_home", {"folder_id": home}, (), data["explorer_notes"][home]),
        ("explorer_shortcuts", {"folder_id": shortcut}, (), data["explorer_notes"][shortcut]),
        ("explorer_unfiled", {"unfiled": "true"}, (), data["unfiled"]),
        ("explorer_root", {}, [data["root"]], data["root_notes"]),
        ("explorer_outline", {"parent_item_id": fixture.uid(0)}, (), data["outline"]),
    ):
        yield name, "explorer/children", filters, folders, notes


def verify(client, data, cases):
    digest = hashlib.sha256()
    counts = {}
    for name, endpoint, filters, folders, notes in cases:
        # Walk both streams end to end. Memory expectations include every UUID
        # in order and cover same-time and same-outline-order tie breaks.
        expected = [*(row.pk for row in folders), *(str(row.pk) for row in notes)]
        seen = []
        offsets = [*range(0, len(expected), PAGE_SIZE), len(expected)]
        for offset in offsets:
            payload = read(client, endpoint, {
                **filters, "offset": offset, "limit": PAGE_SIZE,
            }).json()
            if endpoint == "items":
                received = [row["item_id"] for row in payload["results"]]
            else:
                received = [row["id"] for row in payload["folders"]]
                for row in payload["folders"]:
                    require(row["direct_count"] == data["direct_counts"][row["id"]],
                            f"{name} incorrect direct_count: {row['id']}")
                received.extend(row["item_id"] for row in payload["notes"])
                require(payload["folders_truncated"] == (offset + PAGE_SIZE < len(folders)),
                        f"{name} incorrect folders_truncated: {offset}")
            wanted = expected[offset:offset + PAGE_SIZE]
            require(received == wanted, f"{name} offset {offset}, first UUID/order mismatch")
            require(payload["next_offset"] ==
                    (offset + PAGE_SIZE if offset + PAGE_SIZE < len(expected) else None),
                    f"{name} incorrect next_offset: {offset}")
            seen.extend(received)
            digest.update(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode())
        require(seen == expected and len(seen) == len(set(seen)), f"{name} incomplete stream")
        counts[name] = {"rows": len(seen), "requests_including_empty_tail": len(offsets)}
    for folder in (data["foreign_folder"], data["archived"]):
        for endpoint, key in (("items", "node_id"), ("explorer/children", "folder_id")):
            require(client.get(API + endpoint, {key: folder.pk}).status_code == 404,
                    f"hidden folder returned in {endpoint}")
    require(client.get(API + "explorer/children",
                       {"parent_item_id": fixture.uid("foreign")}).status_code == 404,
            "foreign outline parent visible")
    home, shortcut = data["home"].pk, data["shortcut"].pk
    for folder, as_shortcut in ((home, False), (shortcut, True)):
        rows = read(client, "explorer/children", {"folder_id": folder}).json()["notes"]
        target = next(row for row in rows if row["item_id"] == str(fixture.uid(0)))
        require(target["shortcut"] == as_shortcut and target["child_count"] == 15,
                "legacy home / shortcut / visible child count changed")
    for data_filter in ({"node_id": data["root"].pk, "deleted": "true"},
                        {"unfiled": "true", "deleted": "true"}):
        ids = [row["item_id"] for row in read(client, "items", data_filter).json()["results"]]
        expected = [str(fixture.uid("deleted"))] if "node_id" in data_filter else []
        require(ids == expected, f"deleted combined filter failed: {data_filter}")
    return {"payload_sha256": digest.hexdigest(), "streams": counts}


def list_profile(client, cases, repetitions):
    measurements, jobs, plans = {}, [], {}
    for name, endpoint, filters, folders, notes in cases:
        length = len(folders) + len(notes)
        last = max(0, (length - 1) // PAGE_SIZE * PAGE_SIZE)
        offsets = sorted({0, (last // PAGE_SIZE // 2) * PAGE_SIZE, last})
        for offset in offsets:
            label = f"{name}/{offset}"
            samples = measurements[label] = {"first_session": None, "warm": []}
            jobs.append((label, endpoint, {**filters, "offset": offset, "limit": PAGE_SIZE}, samples))

    def sample(job, first, with_plan=False):
        label, endpoint, args, rows = job
        recorder = Recorder()
        _, metrics = recorder.measure(lambda: read(client, endpoint, args))
        if first:
            rows["first_session"] = {key: round(val, 3) for key, val in metrics.items()}
        else:
            rows["warm"].append(metrics)
        if with_plan:
            plans[label] = explain(recorder)

    for job in jobs:
        connection.close()
        sample(job, first=True)
    order = random.Random(90)
    for _ in range(repetitions):
        order.shuffle(jobs)
        for job in jobs:
            sample(job, first=False)
    for job in jobs:
        sample(job, first=False, with_plan=True)
        job[-1]["warm"].pop()
    return {
        label: {"first_session": rows["first_session"], "warm": distribution(rows["warm"]),
                "explain": plans[label]}
        for label, rows in measurements.items()
    }


def search_profile(data, repetitions):
    service = SearchService()
    filters = SearchFilters(owner_id=data["owner"].pk)
    visible = {item.pk for item in data["library_scopes"]["library"]}
    cases = fixture.search_cases()
    measurements, groups, plans, outcomes = defaultdict(list), defaultdict(list), {}, {}

    def sample(case, first=False, with_plan=False):
        group, query, expected = case
        recorder = Recorder()
        page, metrics = recorder.measure(lambda: service.search(filters, query, limit=5))
        ids = [hit.item_id for hit in page.hits]
        require(set(ids) <= visible and len(set(ids)) == len(ids), f"search isolation: {query}")
        require(not ids if group == "foreign" else bool(ids), f"search hits: {query}")
        require(expected is None or ids[0] == expected, f"search expected rank 1: {query}")
        payload = json.dumps(asdict(page), sort_keys=True, ensure_ascii=False, default=str)
        signature = hashlib.sha256(payload.encode()).hexdigest()
        if first:
            outcomes[query] = {"group": group, "hits": [str(pk) for pk in ids],
                               "payload_sha256": signature, "first_session_ms": round(metrics["total_ms"], 3)}
        else:
            require(outcomes[query]["payload_sha256"] == signature, f"search instability: {query}")
        if with_plan:
            plans[group] = {"query": query, **explain(recorder)}
        elif not first:
            measurements[query].append(metrics)
            groups[group].append(metrics)

    for case in cases:
        connection.close()
        sample(case, first=True)
    order = random.Random(90)
    for _ in range(repetitions):
        order.shuffle(cases)
        for case in cases:
            sample(case)
    for group in ("code", "common", "rare"):
        sample(next(case for case in fixture.search_cases() if case[0] == group), with_plan=True)
    return {
        "distinct_queries": len(cases),
        "warm": distribution([row for group in groups.values() for row in group]),
        "by_group": {group: distribution(rows) for group, rows in groups.items()},
        "cases": {query: {**outcomes[query], "warm": distribution(rows)}
                  for query, rows in measurements.items()},
        "explain": plans,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--list-repetitions", type=int, default=20)
    parser.add_argument("--search-repetitions", type=int, default=3)
    args = parser.parse_args()
    config = connection.settings_dict
    require(os.environ.get("G04_ISOLATED") == "YES" and connection.vendor == "postgresql"
            and config["NAME"] == "kt_g04_benchmark" and config["HOST"] == "127.0.0.1",
            "G04 requires explicit opt-in and local kt_g04_benchmark PostgreSQL")
    require(args.list_repetitions > 0 and args.search_repetitions > 0,
            "repetition counts must be positive")
    with connection.cursor() as cursor:
        cursor.execute("SHOW server_version")
        postgres = cursor.fetchone()[0]
    data = fixture.seed()
    fixture.vacuum_analyze()
    client = Client(HTTP_HOST="127.0.0.1")
    client.force_login(data["owner"])
    cases = list(scenarios(data))
    print("Fixture ready; measuring library and explorer", flush=True)
    library = list_profile(client, cases, args.list_repetitions)
    print("List scenarios measured; measuring SearchService", flush=True)
    args.output.write_text(json.dumps({"status": "INCOMPLETE", "list": library}, indent=2) + "\n", encoding="utf-8")
    search = search_profile(data, args.search_repetitions)
    print("Search measured; verifying all pagination streams", flush=True)
    verification = verify(client, data, cases)
    report = {
        "environment": {"postgres": postgres, "python": platform.python_version(),
                        "django": django.get_version(), "platform": platform.platform()},
        "fixture": {"active_owner_items": fixture.ITEMS, "owner_topics": fixture.TOPICS,
                    "active_owner_memberships": data["membership_count"],
                    "foreign_items": 1, "deleted_owner_items": 1},
        "list": library, "search": search, "verification": verification,
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(f"Stored {len(library)} list scenarios and {search['distinct_queries']} search cases",
          flush=True)


if __name__ == "__main__":
    main()
