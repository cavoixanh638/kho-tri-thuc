"""Compare exact cosine retrieval and pgvector HNSW in a disposable database."""

import argparse
from contextlib import ExitStack, contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import secrets
import socket
import struct
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory, TemporaryFile
from time import perf_counter_ns

import numpy as np
import psycopg
from psycopg.adapt import Dumper
from psycopg.pq import Format
from psycopg.types import TypeInfo


DIMENSIONS = 1024
K = 5
M = 16
EF_CONSTRUCTION = 64
EF_SEARCH_VALUES = (20, 40, 80, 160)
SEED = 20261220
VECTOR_HEADER = struct.pack("!hh", DIMENSIONS, 0)
SQL = "SELECT id FROM documents ORDER BY embedding <=> %b::vector LIMIT 5"
INDEX = "documents_hnsw"


def read_input(path):
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
        source.seek(0)
        with np.load(source, allow_pickle=False) as archive:
            if set(archive.files) != {"documents", "queries", "targets"}:
                raise ValueError("NPZ must contain documents, queries and targets")
            documents, queries, targets = (archive[key] for key in ("documents", "queries", "targets"))
    for name, vectors, minimum in (("documents", documents, K), ("queries", queries, 1)):
        if (vectors.dtype != np.float32 or vectors.ndim != 2 or vectors.shape[1] != DIMENSIONS
                or vectors.shape[0] < minimum):
            raise ValueError(f"{name} must be float32 with shape (N >= {minimum}, {DIMENSIONS})")
        if not np.isfinite(vectors).all() or not np.allclose(
            np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4, rtol=0.0
        ):
            raise ValueError(f"{name} must have finite, L2-normalized rows")
    if targets.dtype != np.int64 or targets.shape != (len(queries),):
        raise ValueError("targets must be int64 with one ID per query")
    if (targets < 0).any() or (targets >= len(documents)).any():
        raise ValueError("targets must be valid zero-based document IDs")
    return np.ascontiguousarray(documents), np.ascontiguousarray(queries), targets, digest


@contextmanager
def temporary_cluster(pg_bin):
    windows = os.name == "nt"
    executables = {name: pg_bin / (name + (".exe" if windows else "")) for name in ("initdb", "pg_ctl")}
    for name, path in executables.items():
        if not path.is_file():
            raise ValueError(f"{name} is missing from --pg-bin")

    # libpq also reads PGHOSTADDR, PGSERVICE and PGOPTIONS from the process environment.
    pg_env = {key: value for key, value in os.environ.items() if key.upper().startswith("PG")}
    for key in pg_env:
        del os.environ[key]
    try:
        with TemporaryDirectory(prefix="kt-scale-") as work:
            work = Path(work)
            data = work / "cluster"
            pwfile = work / "password"
            user, password = "kt_scale_" + secrets.token_hex(8), secrets.token_hex(32)
            host = "127.0.0.1"
            with socket.socket() as probe:
                probe.bind((host, 0))
                port = probe.getsockname()[1]

            def command(program, *args):
                # A Windows postgres child can keep inherited stdout pipes open.
                with TemporaryFile() as output:
                    result = subprocess.run(
                        [str(executables[program]), *map(str, args)], stdin=subprocess.DEVNULL,
                        stdout=output, stderr=subprocess.STDOUT, timeout=120,
                        creationflags=subprocess.CREATE_NO_WINDOW if windows else 0,
                    )
                if result.returncode:
                    raise RuntimeError(f"{program} {args[0]} failed in the temporary cluster")

            pwfile.write_text(password + "\n", encoding="ascii")
            try:
                command("initdb", "-D", data, "-U", user, "--encoding=UTF8", "--locale=C",
                        "--auth=scram-sha-256", f"--pwfile={pwfile}", "--no-instructions")
            finally:
                pwfile.unlink()

            def connect():
                conn = psycopg.connect(
                    host=host, hostaddr=host, port=port, user=user, password=password,
                    dbname="postgres", sslmode="disable", connect_timeout=5,
                    autocommit=True, prepare_threshold=None,
                )
                try:
                    actual = conn.execute("SHOW data_directory").fetchone()[0]
                    if not Path(actual).samefile(data):
                        raise RuntimeError("PostgreSQL connection did not reach the temporary cluster")
                except BaseException:
                    conn.close()
                    raise
                return conn

            with (data / "postgresql.conf").open("a", encoding="ascii") as config:
                config.write(
                    f"\nlisten_addresses = '{host}'\nport = {port}\nunix_socket_directories = ''\n"
                    "max_connections = 12\nshared_buffers = 256MB\nmaintenance_work_mem = 256MB\n"
                    "max_parallel_maintenance_workers = 0\nmax_parallel_workers_per_gather = 0\njit = off\n"
                )
            try:
                command("pg_ctl", "start", "-D", data, "-l", work / "postgres.log", "-w", "-t", 90)
                postmaster_pid = int((data / "postmaster.pid").read_text(encoding="utf-8").splitlines()[0])
                yield connect, postmaster_pid
            finally:
                if (data / "postmaster.pid").is_file():
                    command("pg_ctl", "stop", "-D", data, "-w", "-t", 90, "-m", "fast")
    finally:
        os.environ.update(pg_env)


def memory(pid):
    """Return the OS resident size and the process-lifetime high-water mark."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
                    "PagefileUsage", "PeakPagefileUsage",
                )
            ]

        kernel = ctypes.windll.kernel32
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        process = kernel.OpenProcess(0x0400 | 0x0010, False, pid)
        if not process:
            return None
        try:
            counters = Counters()
            counters.cb = ctypes.sizeof(counters)
            get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
            get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
            if not get_memory(process, ctypes.byref(counters), counters.cb):
                return None
            return {"rss_bytes": counters.WorkingSetSize, "peak_rss_bytes": counters.PeakWorkingSetSize}
        finally:
            kernel.CloseHandle(process)

    try:
        status = Path(f"/proc/{pid}/status").read_text(encoding="utf-8")
    except OSError:
        return None
    values = {key: int(fields.split()[0]) * 1024 for key, fields in (
        line.split(":", 1) for line in status.splitlines() if line.startswith(("VmRSS:", "VmHWM:"))
    )}
    return {"rss_bytes": values.get("VmRSS"), "peak_rss_bytes": values.get("VmHWM")}


def register_vector(conn):
    info = TypeInfo.fetch(conn, "vector")
    info.register(conn)

    class VectorDumper(Dumper):
        format = Format.BINARY
        oid = info.oid

        def dump(self, vector):
            return VECTOR_HEADER + vector.astype(">f4", copy=False).tobytes()

    conn.adapters.register_dumper(np.ndarray, VectorDumper)


def numpy_searcher(documents, queries):
    inverse_document_norms = np.reciprocal(np.linalg.norm(documents, axis=1))
    inverse_query_norms = np.reciprocal(np.linalg.norm(queries, axis=1))

    def search(index):
        scores = documents @ queries[index]
        scores *= inverse_document_norms
        scores *= inverse_query_norms[index]
        partial = np.argpartition(scores, -K)[-K:]
        boundary = scores[partial].min()
        above = partial[scores[partial] > boundary]
        tied = np.flatnonzero(scores == boundary)[: K - len(above)]
        candidates = np.concatenate((above, tied))
        return candidates[np.lexsort((candidates, -scores[candidates]))].tolist()

    return search, inverse_document_norms.nbytes + inverse_query_norms.nbytes


def scan_nodes(node):
    active = node["Actual Loops"] > 0 and node.get("Relation Name") == "documents"
    if active:
        yield {field: node[field] for field in (
            "Node Type", "Relation Name", "Index Name", "Actual Rows", "Actual Loops",
        ) if field in node}
    for child in node.get("Plans", ()):
        yield from scan_nodes(child)


def explain(conn, query):
    explained = conn.execute("EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) " + SQL, (query,)).fetchone()[0][0]
    plan = explained["Plan"]
    return {
        "scans": list(scan_nodes(plan)),
        "rows": plan["Actual Rows"],
        "shared_hit_blocks": plan.get("Shared Hit Blocks", 0),
        "shared_read_blocks": plan.get("Shared Read Blocks", 0),
        "server_execution_ms": explained["Execution Time"],
    }


def pg_searcher(conn, queries, document_count, probe_indices, ef_search):
    register_vector(conn)
    if ef_search is None:
        conn.execute("SET enable_indexscan = off")
        conn.execute("SET enable_bitmapscan = off")
        expected = "Seq Scan"
        planner_override = {"enable_indexscan": False, "enable_bitmapscan": False}
        natural = None
    else:
        conn.execute("SELECT set_config('hnsw.ef_search', %s, false)", (str(ef_search),))
        natural = explain(conn, queries[probe_indices[0]])
        conn.execute("SET enable_seqscan = off")
        expected = "Index Scan"
        planner_override = {"enable_seqscan": False}

    plans = [explain(conn, queries[index]) for index in probe_indices]
    for plan in plans:
        scans = plan["scans"]
        if len(scans) != 1 or plan["rows"] != K or scans[0]["Node Type"] != expected:
            raise RuntimeError(f"Expected executed PostgreSQL {expected}")
        scan = scans[0]
        if ef_search is None and scan["Actual Rows"] != document_count:
            raise RuntimeError("PostgreSQL exact plan did not visit all documents")
        if ef_search is not None and scan.get("Index Name") != INDEX:
            raise RuntimeError("PostgreSQL approximate plan did not use the benchmark HNSW index")
    if ef_search is not None and conn.execute("SHOW hnsw.ef_search").fetchone()[0] != str(ef_search):
        raise RuntimeError("Unexpected effective hnsw.ef_search")

    def search(index):
        return [row[0] for row in conn.execute(SQL, (queries[index],)).fetchall()]

    return search, {"ef_search": ef_search, "planner_override": planner_override,
                    "checked_plans": plans, "unforced_plan": natural}


def distribution(samples):
    ordered = sorted(samples)
    return {
        "samples": len(ordered),
        "p50_ms": float(np.median(ordered)),
        "p95_ms": ordered[math.ceil(0.95 * len(ordered)) - 1],
    }


def measure(searchers, count, warmup_queries, repeats):
    arms = list(searchers)
    rng = np.random.default_rng(SEED)
    latencies = {name: [] for name in arms}
    rankings = {name: [None] * count for name in arms}

    def arm_order(position):
        shift = position % len(arms)
        return arms[shift:] + arms[:shift]

    for position, index in enumerate(rng.permutation(count)[:warmup_queries]):
        for name in arm_order(position):
            searchers[name](index)

    for repeat in range(repeats):
        for position, index in enumerate(rng.permutation(count)):
            for name in arm_order(position + repeat):
                start = perf_counter_ns()
                ids = searchers[name](index)
                latencies[name].append((perf_counter_ns() - start) / 1e6)
                if repeat == 0:
                    rankings[name][index] = ids

    return rankings, {name: distribution(samples) for name, samples in latencies.items()}


def quality(rankings, targets, references, document_count):
    results = {}
    for name, ranked in rankings.items():
        for ids in ranked:
            if len(ids) > K or len(set(ids)) != len(ids) or any(not 0 <= item < document_count for item in ids):
                raise RuntimeError(f"{name} returned invalid result IDs")
        hits = {
            "top1": np.array([target in ids[:1] for ids, target in zip(ranked, targets)]),
            "top5": np.array([target in ids for ids, target in zip(ranked, targets)]),
        }
        results[name] = {
            "gold": {metric: {"hits": int(mask.sum()), "rate": float(mask.mean())} for metric, mask in hits.items()},
            "short_results": sum(len(ids) != K for ids in ranked),
            "vs_exact": {},
        }
        for reference in references:
            exact = rankings[reference]
            if any(len(ids) != K for ids in exact):
                raise RuntimeError(f"{reference} returned fewer than {K} exact neighbors")
            compare = {
                "neighbor_top1_agreement": sum(a[:1] == b[:1] for a, b in zip(ranked, exact)) / len(targets),
                "neighbor_recall_at_5": sum(len(set(a).intersection(b)) for a, b in zip(ranked, exact))
                / (K * len(targets)),
            }
            for metric, mask in hits.items():
                k = 1 if metric == "top1" else K
                exact_mask = np.array([target in ids[:k] for ids, target in zip(exact, targets)])
                compare[metric] = {
                    "gains": int((mask & ~exact_mask).sum()),
                    "losses": int((exact_mask & ~mask).sum()),
                }
            results[name]["vs_exact"][reference] = compare
    return results


def benchmark(args):
    python_before_input = memory(os.getpid())
    documents, queries, targets, digest = read_input(args.input)
    numpy_search, norm_bytes = numpy_searcher(documents, queries)
    python_after_input = memory(os.getpid())
    print(f"Validated {len(documents):,} documents and {len(queries):,} queries", flush=True)

    with temporary_cluster(args.pg_bin) as (connect, postmaster_pid), ExitStack() as stack:
        postmaster_before = memory(postmaster_pid)
        with connect() as admin:
            admin.execute("CREATE EXTENSION vector")
            extension = admin.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()[0]
            settings = {name: admin.execute("SELECT current_setting(%s)", (name,)).fetchone()[0] for name in (
                "server_version", "shared_buffers", "maintenance_work_mem",
                "max_parallel_maintenance_workers", "max_parallel_workers_per_gather", "jit",
            )}
            register_vector(admin)
            admin.execute("CREATE TABLE documents (id integer NOT NULL, embedding vector(1024) NOT NULL)")
            with admin.cursor().copy("COPY documents (id, embedding) FROM STDIN (FORMAT BINARY)") as copy:
                copy.set_types(["int4", "vector"])
                for id_, embedding in enumerate(documents):
                    copy.write_row((id_, embedding))
            admin.execute("VACUUM ANALYZE documents")

        print("Building HNSW index", flush=True)
        with connect() as builder:
            table_bytes = builder.execute("SELECT pg_table_size('documents')").fetchone()[0]
            build_before = memory(builder.info.backend_pid)
            start = perf_counter_ns()
            builder.execute(f"CREATE INDEX {INDEX} ON documents USING hnsw (embedding vector_cosine_ops) "
                            f"WITH (m = {M}, ef_construction = {EF_CONSTRUCTION})")
            build_ms = (perf_counter_ns() - start) / 1e6
            build_after = memory(builder.info.backend_pid)
            index_bytes, total_bytes = builder.execute(
                "SELECT pg_relation_size(%s::regclass), pg_total_relation_size('documents')", (INDEX,)
            ).fetchone()

        searchers = {"numpy_exact": numpy_search}
        pg_sessions = {}
        pg_plans = {}
        probe_indices = np.random.default_rng(SEED).permutation(len(queries))[:3]
        for ef_search in (None, *EF_SEARCH_VALUES):
            name = "postgres_exact" if ef_search is None else f"hnsw_ef_{ef_search}"
            conn = stack.enter_context(connect())
            pg_sessions[name] = conn.info.backend_pid
            searchers[name], pg_plans[name] = pg_searcher(conn, queries, len(documents), probe_indices, ef_search)

        sql_memory_before = {name: memory(pid) for name, pid in pg_sessions.items()}
        warmup_queries = min(args.warmup_queries, len(queries))
        print(f"Measuring {len(searchers)} arms, {warmup_queries} warm-up queries and {args.repeats} passes", flush=True)
        rankings, latency = measure(searchers, len(queries), warmup_queries, args.repeats)
        sql_memory_after = {name: memory(pid) for name, pid in pg_sessions.items()}
        postmaster_after = memory(postmaster_pid)
        python_after_search = memory(os.getpid())

    references = ("numpy_exact", "postgres_exact")
    results = quality(rankings, targets, references, len(documents))
    for name, result in results.items():
        result["latency"] = latency[name]
        result["latency_speedup_vs_exact"] = {
            reference: {key: latency[reference][key] / latency[name][key] if latency[name][key] else None
                        for key in ("p50_ms", "p95_ms")}
            for reference in references
        }
        if name in pg_sessions:
            result["postgres"] = pg_plans[name]
            result["postgres"]["backend_memory"] = {"before_warmup": sql_memory_before[name],
                                                     "after_measurement": sql_memory_after[name]}

    return {
        "schema_version": 1,
        "input": {"sha256": digest, "documents": len(documents), "queries": len(queries), "dimensions": DIMENSIONS},
        "environment": {"os": platform.system(), "arch": platform.machine(), "logical_cpus": os.cpu_count(),
                        "python": platform.python_version(), "numpy": np.__version__, "psycopg": psycopg.__version__,
                        "blas_thread_env": {name: int(value) for name in (
                            "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
                        ) if (value := os.environ.get(name, "")).isascii() and value.isdecimal()},
                        "postgres": settings, "pgvector": extension},
        "protocol": {"metric": "cosine", "k": K, "warmup_queries_per_arm": warmup_queries,
                     "passes": args.repeats, "seed": SEED, "active_query_concurrency": 1,
                     "p95": "nearest_rank", "quality_pass": 1},
        "storage": {"pg_table_including_toast_bytes": table_bytes, "pg_hnsw_index_bytes": index_bytes,
                    "pg_total_relation_bytes": total_bytes, "numpy_document_array_bytes": documents.nbytes,
                    "numpy_query_array_bytes": queries.nbytes, "numpy_inverse_norm_arrays_bytes": norm_bytes},
        "index_build": {"m": M, "ef_construction": EF_CONSTRUCTION, "wall_ms": build_ms,
                        "backend_memory": {"before": build_before, "after": build_after}},
        "memory": {"source": "Windows working set" if os.name == "nt" else "Linux procfs when available",
                   "python_shared_client": {"before_input": python_before_input, "after_input": python_after_input,
                                            "after_measurement": python_after_search},
                   "postgres_postmaster": {"after_startup": postmaster_before, "after_measurement": postmaster_after}},
        "arms": results,
    }


def write_report(path, report):
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", delete=False,
                            dir=path.parent, prefix=".kt-scale-", suffix=".json") as stream:
        pending = Path(stream.name)
        try:
            json.dump(report, stream, ensure_ascii=False, allow_nan=False, indent=2)
            stream.write("\n")
            stream.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def positive_int(value):
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--pg-bin", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--warmup-queries", type=positive_int, default=24)
    parser.add_argument("--repeats", type=positive_int, default=3)
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error("--input must be an existing NPZ file")
    if not args.out.parent.is_dir() or args.out.is_dir():
        parser.error("--out must be a file in an existing directory")
    if args.out.resolve() == args.input.resolve() or (args.out.exists() and args.out.samefile(args.input)):
        parser.error("--out must refer to a different file from --input")
    try:
        write_report(args.out, benchmark(args))
    except (OSError, RuntimeError, ValueError, psycopg.Error) as error:
        parser.exit(1, f"Benchmark failed: {error}\n")
    print("Wrote aggregate benchmark JSON", flush=True)


if __name__ == "__main__":
    main()
