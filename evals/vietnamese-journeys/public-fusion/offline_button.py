"""Exercise the authenticated offline search button and open its results over Django's HTTP stack."""

import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from math import ceil
import os
from pathlib import Path
import secrets
import selectors
import shutil
import socket
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile
from threading import Thread
from time import monotonic, perf_counter, sleep
from unittest.mock import patch
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT.parent / "eval-work"
BACKEND = ROOT / "apps/backend"
API = "/api/v1/search"
BUTTON_LIMIT = 5
DEFAULT_LIMIT = 25
SCOPE_FIELDS = ("topic_id", "project_id", "tag_id", "exclude_item_id")
CORPUS_SHA = "55e801155d4da1c525283921560ba8d85237259a58c78ad3b98245353ec042ec"
DEEP_SHA = "58996846bed1bfe39305568c6798947f658ec8c55facc201a4842340c0766571"
DEFAULT_SHA = "b5f794470046231a650f81de95f8d05abe7b3737b00efac94bdb98a5c19ac3da"
PUBLISHED_DEFAULT_SHA = "65595b1615682d5b25f75344799fc5107993aad1860f7eac2eca336f73447cbc"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_line(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"


def write(path, value):
    pending = path.with_suffix(path.suffix + ".pending")
    pending.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    pending.replace(path)


def keyed(rows):
    mapping = {row["id"]: row for row in rows}
    if len(mapping) != len(rows):
        raise ValueError("Duplicate input ID")
    return mapping


def checked(path, digest):
    if sha(path) != digest:
        raise ValueError(f"Pinned input digest mismatch: {path}")
    return read(path)


def load_baselines(default_path, deep_path):
    if not default_path.exists():
        default_path = HERE.parent / "public-1000/positions.jsonl"
    if default_path.suffix == ".jsonl":
        if sha(default_path) != PUBLISHED_DEFAULT_SHA:
            raise ValueError("Published default-position digest mismatch")
        positions = [json.loads(line) for line in default_path.read_bytes().splitlines()]
        defaults = keyed([{"id": row["id"], "default": {"ids": row["default"]}} for row in positions])
        default_digest, default_mode = PUBLISHED_DEFAULT_SHA, "published top five"
    else:
        defaults = keyed(checked(default_path, DEFAULT_SHA)["results"])
        default_digest, default_mode = DEFAULT_SHA, "saved full default page"
    if not deep_path.exists():
        deep_path = HERE / "context-replay.zip"
    if deep_path.suffix == ".zip":
        with ZipFile(deep_path) as archive:
            payload = archive.read("context-pages-1000.json")
        if hashlib.sha256(payload).hexdigest() != DEEP_SHA:
            raise ValueError("Published deep-context page digest mismatch")
        deep = keyed(json.loads(payload)["rows"])
    else:
        deep = keyed(checked(deep_path, DEEP_SHA)["rows"])
    return defaults, deep, default_digest, default_mode


def backend_digest(backend):
    files = {path.relative_to(backend).as_posix(): sha(path) for path in sorted(backend.rglob("*.py"))}
    return hashlib.sha256(json_line(files).encode()).hexdigest()


def isolated_env():
    # Pass only operating-system essentials into PostgreSQL and the app child.
    allowed = {"SYSTEMROOT", "WINDIR", "COMSPEC", "SYSTEMDRIVE", "PATH", "PATHEXT", "TEMP", "TMP", "TMPDIR",
               "LOCALAPPDATA", "APPDATA", "USERPROFILE", "HOME", "LANG", "LC_ALL", "NUMBER_OF_PROCESSORS"}
    return {key: value for key, value in os.environ.items() if key.upper() in allowed}


@contextmanager
def disposable_database(pg_bin, temp):
    import psycopg

    cluster, log, pwfile = (temp / name for name in ("cluster", "postgres.log", "password"))
    user, database, password = "kt_button_eval", "kt_button_eval", secrets.token_urlsafe(32)
    host = "127.0.0.1"
    with socket.socket() as probe:
        probe.bind((host, 0))
        port = str(probe.getsockname()[1])

    def command(program, *arguments):
        executable = pg_bin / (program + (".exe" if os.name == "nt" else ""))
        # The Windows server may retain an inherited pipe after pg_ctl exits.
        with TemporaryFile() as output:
            process = subprocess.run([str(executable), *map(str, arguments)], env=isolated_env(), stdout=output,
                                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=80,
                                     creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            if process.returncode:
                output.seek(0)
                raise RuntimeError(f"{program} failed: {output.read().decode(errors='replace')}")

    pwfile.write_text(password + "\n", encoding="ascii")
    try:
        command("initdb", "-D", cluster, "-U", user, "--encoding=UTF8", "--locale=C",
                "--auth=scram-sha-256", f"--pwfile={pwfile}", "--no-sync", "--no-instructions")
    finally:
        pwfile.unlink()
    try:
        command("pg_ctl", "start", "-D", cluster, "-l", log, "-w", "-t", 30,
                "-o", f"-p {port} -h {host} -c fsync=off -c max_connections=8")
        with psycopg.connect(host=host, port=port, user=user, password=password, dbname="postgres",
                             connect_timeout=3, autocommit=True) as admin:
            admin.execute("CREATE DATABASE kt_button_eval")
        yield {"POSTGRES_DB": database, "POSTGRES_HOST": host, "POSTGRES_PORT": port,
               "POSTGRES_USER": user, "POSTGRES_PASSWORD": password}
    finally:
        if (cluster / "postmaster.pid").exists():
            command("pg_ctl", "stop", "-D", cluster, "-m", "fast", "-w", "-t", 30)


def set_network_guard(host, port):
    """Gate process-wide Python socket/DNS calls before Django or model imports."""
    allowed = (host, port)
    blocked = Counter()
    socketpair_code = getattr(socket.socketpair, "__code__", None) if os.name == "nt" else None
    resolutions = {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex",
                   "socket.gethostbyaddr", "socket.getnameinfo"}
    launch = {"subprocess.Popen", "os.system", "os.startfile", "os.startfile/2", "os.posix_spawn",
              "os.spawn", "os.exec", "os.fork", "os.forkpty", "_winapi.CreateProcess"}

    def gate(event, args):
        if event == "socket.connect" and args[1] == allowed:
            return
        # Windows asyncio builds its self-pipe using a transient, paired localhost socket.
        if event == "socket.bind" and args[1] in {(host, 0), ("::1", 0)}:
            return
        if (event == "socket.connect" and socketpair_code is not None
                and sys._getframe(1).f_code is socketpair_code and args[1][0] in {host, "::1"}):
            return
        if event == "socket.getaddrinfo" and tuple(args[:2]) == allowed:
            return
        if event in launch:
            # Optional runtime probes can try local utilities during import. Never
            # start a child process or treat a refused launch as a network packet.
            target = Path(args[0]).name if event == "subprocess.Popen" and isinstance(args[0], str) else event
            print(f"Offline worker refused process launch: {target}", flush=True)
            raise PermissionError(f"Offline acceptance blocked {event}")
        if event in resolutions | {"socket.connect", "socket.sendto", "socket.sendmsg", "socket.bind"}:
            frame = sys._getframe(1)
            blocked[(event, Path(frame.f_code.co_filename).name, frame.f_code.co_name)] += 1
            raise PermissionError(f"Offline acceptance blocked {event}")

    sys.addaudithook(gate)

    def connect(address):
        with socket.socket() as sock:
            sock.settimeout(1)
            sock.connect(address)

    def datagram():
        with socket.socket(type=socket.SOCK_DGRAM) as sock:
            sock.sendto(b"offline self-test", ("192.0.2.1", 443))

    checks = {"dns": lambda: socket.getaddrinfo("example.invalid", 443),
              "external_tcp": lambda: connect(("192.0.2.1", 443)),
              "external_udp": datagram,
              "wrong_local_port": lambda: connect((host, port % 65535 + 1)),
              "subprocess": lambda: subprocess.run([sys.executable, "-c", "pass"], check=True)}
    for name, attempt in checks.items():
        try:
            attempt()
        except PermissionError as error:
            if not str(error).startswith("Offline acceptance blocked "):
                raise
        else:
            raise RuntimeError(f"Offline guard failed: {name}")
    blocked.clear()
    return blocked


def packet(directory, index, kind):
    return directory / f"pg-{index}.{kind}"


def relay(local, server):
    with selectors.DefaultSelector() as ready:
        ready.register(local, selectors.EVENT_READ, server)
        ready.register(server, selectors.EVENT_READ, local)
        while ready.get_map():
            for active, _ in ready.select():
                if data := active.fileobj.recv(65536):
                    active.data.sendall(data)
                else:
                    ready.unregister(active.fileobj)
                    active.data.shutdown(socket.SHUT_WR)


def appcontainer_network(directory, db_port):
    from offline_button_lowbox import assert_isolated

    assert_isolated()
    # These listeners belong to the host. They are reachable in the parent control
    # and the kernel must keep them inaccessible from this capability-free process.
    probes = [(socket.AF_INET, ("127.0.0.1", db_port))]
    if "KT_ISOLATED_PROBE_V6" in os.environ:
        probes.append((socket.AF_INET6, ("::1", int(os.environ["KT_ISOLATED_PROBE_V6"]))))
    for family, address in probes:
        with socket.socket(family) as probe:
            probe.settimeout(1.5)
            try:
                probe.connect(address)
            except (TimeoutError, PermissionError) as error:
                print(f"AppContainer native {family.name} host connection blocked ({error.__class__.__name__}, "
                      f"WinError={getattr(error, 'winerror', None)})", flush=True)
            else:
                raise RuntimeError("Unexpected native network access from the offline AppContainer")

    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)

    def forward():
        try:
            with listener:
                index = 0
                while True:
                    with listener.accept()[0] as local:
                        request = packet(directory, index, "request")
                        shared = packet(directory, index, "share")
                        request.touch()
                        deadline = monotonic() + 10
                        while not shared.exists():
                            if monotonic() >= deadline:
                                raise TimeoutError("The host did not hand off a PostgreSQL socket")
                            sleep(0.02)
                        with socket.fromshare(shared.read_bytes()) as server:
                            if server.getpeername() != ("127.0.0.1", db_port):
                                raise RuntimeError("Unexpected inherited socket endpoint")
                            shared.unlink()
                            relay(local, server)
                    index += 1
        except Exception as error:
            print(f"PostgreSQL relay stopped: {type(error).__name__}: {error}", file=sys.stderr, flush=True)

    port = listener.getsockname()[1]
    Thread(target=forward, daemon=True, name="disposable-postgresql-relay").start()
    return port


def offer_db_socket(directory, index, port, pid):
    request = packet(directory, index, "request")
    if not request.exists():
        return None
    request.unlink()
    upstream = socket.create_connection(("127.0.0.1", port), timeout=3)
    try:
        upstream.setblocking(True)
        staged = packet(directory, index, "pending")
        staged.write_bytes(upstream.share(pid))
        staged.replace(packet(directory, index, "share"))
        return upstream
    except BaseException:
        upstream.close()
        raise


def read_output_chunk(output, offset):
    if not output.exists():
        return offset
    with output.open("r", encoding="utf-8", errors="replace") as stream:
        stream.seek(offset)
        sys.stdout.write(stream.read())
        sys.stdout.flush()
        return stream.tell()


def run_appcontainer(args, db, env, paths, app_hash):
    from offline_button_lowbox import IsolatedProcess, private_profile

    temp, data_path, journal, header_path = paths
    with private_profile(temp) as sid:
        print("Staging the Windows AppContainer runtime and public inputs", flush=True)
        # Recreate the interpreter locally. Its executable and the model directories
        # otherwise lack the disposable SID permission, and their ACLs stay intact.
        runtime = temp / "runtime"
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "site-packages", "tcl", "test", "Tools")
        shutil.copytree(sys.base_prefix, runtime, ignore=ignore)
        shutil.copytree(Path(sys.prefix) / "Lib/site-packages", runtime / "Lib/site-packages",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        staged_root = temp / "repo"
        shutil.copytree(BACKEND, staged_root / "apps/backend", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        if backend_digest(staged_root / "apps/backend") != app_hash:
            raise RuntimeError("Application changed during staging. Retry with the final code snapshot.")
        staged_eval = staged_root / "evals/vietnamese-journeys"
        staged_fusion = staged_eval / "public-fusion"
        staged_fusion.mkdir(parents=True)
        for name in ("offline_button.py", "offline_button_lowbox.py"):
            shutil.copy2(HERE / name, staged_fusion / name)
        for name in ("scenario_matrix.py", "evaluate.py"):
            shutil.copy2(HERE.parent / name, staged_eval / name)
        if env["SEARCH_BGE_MODEL_DIR"]:
            shutil.copytree(env["SEARCH_BGE_MODEL_DIR"], temp / "bge-reranker")
            env["SEARCH_BGE_MODEL_DIR"] = str(temp / "bge-reranker")
        for key, default, destination in (("SEARCH_DEEP_MODEL_DIR", "models/bge-m3", "bge-m3"),
                                          ("SEARCH_DEEP_CACHE_DIR", "deep-search-cache", "deep-cache")):
            env.setdefault(key, str(Path(env["LOCALAPPDATA"]) / "KhoTriThuc" / default))
            if env["SEARCH_DEEP_MODEL_DIR"] and env[key] and Path(env[key]).is_dir() and not args.lexical:
                shutil.copytree(env[key], temp / destination,
                                ignore=shutil.ignore_patterns("*.download", "*.pending", "*.part", "*.tmp"))
                env[key] = str(temp / destination)
            else:
                env[key] = ""
        if env["SEARCH_DEEP_MODEL_DIR"] and not env["SEARCH_DEEP_CACHE_DIR"]:
            env["SEARCH_DEEP_CACHE_DIR"] = str(temp / "deep-cache")
        script = staged_fusion / "offline_button.py"
        worker_journal, worker_log = temp / "worker.jsonl", temp / "worker.log"
        if journal.exists():
            shutil.copyfile(journal, worker_journal)
        env.update(KT_ISOLATED_WORKER_LOG=str(worker_log), KT_ISOLATED_DIR=str(temp), TEMP=str(temp), TMP=str(temp))
        env["HOME"] = env["USERPROFILE"] = env["LOCALAPPDATA"] = env["APPDATA"] = str(temp)
        with socket.socket(socket.AF_INET6) as ipv6:
            ipv6.bind(("::1", 0))
            ipv6.listen(2)
            address = ipv6.getsockname()
            with socket.socket(socket.AF_INET6) as native_control:
                native_control.settimeout(2)
                native_control.connect(address)
                ipv6.accept()[0].close()
            env["KT_ISOLATED_PROBE_V6"] = str(address[1])
            program = runtime / "python.exe"
            process_args = ("-B", "-u", script, "--worker", data_path, worker_journal, header_path)
            with IsolatedProcess(sid, program, process_args, staged_root, env) as worker:
                print(f"Started Windows AppContainer worker PID {worker.pid} with zero capabilities", flush=True)
                output_offset = checkpoint_size = index = 0
                shared_socket = None
                try:
                    while (exit_status := worker.wait(0.10)) is None:
                        if shared_socket is None:
                            shared_socket = offer_db_socket(temp, index, int(db["POSTGRES_PORT"]), worker.pid)
                        elif not packet(temp, index, "share").exists():
                            shared_socket.close()
                            shared_socket = None
                            index += 1
                        output_offset = read_output_chunk(worker_log, output_offset)
                        if worker_journal.exists() and worker_journal.stat().st_size > checkpoint_size:
                            checkpoint_size = sync_journal(worker_journal, journal, checkpoint_size)
                    read_output_chunk(worker_log, output_offset)
                    sync_journal(worker_journal, journal, checkpoint_size)
                    if exit_status:
                        raise RuntimeError(f"Offline AppContainer worker exited with status {exit_status}")
                finally:
                    if shared_socket is not None:
                        shared_socket.close()


def sync_journal(source, destination, offset):
    if not source.exists():
        return offset
    with source.open("rb") as origin:
        origin.seek(offset)
        block = origin.read()
    valid = block.rfind(b"\n") + 1
    if valid:
        with destination.open("ab" if offset else "wb") as mirror:
            mirror.write(block[:valid])
    return offset + valid


def seed_links(labels, document_urls):
    from catalog.models import Source

    by_label = {label: item_id for item_id, label in labels.items()}
    Source.objects.bulk_create([
        Source(item_id=by_label[label], original_url=url, canonical_url=url,
               identity_hash=hashlib.sha256(url.encode()).hexdigest())
        for label, url in document_urls.items()
    ])


def login(account):
    from django.test import Client

    password = secrets.token_urlsafe(32)
    account.set_password(password)
    account.save(update_fields=["password"])
    client = Client(SERVER_NAME="localhost", enforce_csrf_checks=True)
    path = "/api/v1/session"
    token = client.get(path).json()["csrf_token"]
    response = client.post(path, {"username": account.get_username(), "password": password},
                           content_type="application/json", headers={"X-CSRFToken": token})
    if response.status_code != 200 or response.json().get("username") != account.get_username():
        raise RuntimeError("Test account could not log in through the session API")
    return client


def get(client, path, params=None):
    start = perf_counter()
    response = client.get(path, params)
    elapsed_ms = round((perf_counter() - start) * 1000, 3)
    return {"status": response.status_code, "latency_ms": elapsed_ms}, response.json() if response.status_code == 200 else None


def search(client, params, labels, button=False):
    summary, data = get(client, API, params)
    if data is None:
        return {**summary, "ids": [], "valid": False}
    hits = [{"id": labels[hit["item_id"]], "score": hit["score"],
             "evidence": [{key: evidence[key] for key in ("source", "snippet")} for evidence in hit["evidence"]]}
            for hit in data["results"]]
    ids = [hit["id"] for hit in hits]
    cursor = data["next_cursor"]
    page = {**summary, "ids": ids, "hits": hits, "ranking": data["ranking"], "match_kind": data["match_kind"],
            "can_expand": data["can_expand"], "next_cursor": None if cursor is None else {
                "id": labels[cursor["item_id"]], "score": cursor["score"]},
            "valid": len(ids) == len(set(ids)) and len(ids) <= params["limit"]}
    if not button:
        return page
    page["valid"] &= data["match_kind"] == "other_sources" and cursor is None
    page["opened"] = []
    for hit, label in zip(data["results"], ids, strict=True):
        uuid = hit["item_id"]
        opened, item = get(client, f"/api/v1/items/{uuid}")
        page["opened"].append({**opened, "id": label, "item_id": uuid,
                               "confirmed": bool(item and item["item_id"] == uuid and not item["deleted"])})
    return page


def app_worker(path, journal, header_path):
    db_port = int(os.environ["POSTGRES_PORT"])
    if os.environ["POSTGRES_HOST"] != "127.0.0.1" or os.environ["POSTGRES_DB"] != "kt_button_eval":
        raise ValueError("Expected a disposable database on loopback")
    port = db_port
    if "KT_ISOLATED_DIR" in os.environ:
        port = appcontainer_network(Path(os.environ["KT_ISOLATED_DIR"]), db_port)
        os.environ["POSTGRES_PORT"] = str(port)
    blocked = set_network_guard("127.0.0.1", port)
    payload, header = read(path), read(header_path)
    sys.path[:0] = [str(BACKEND), str(HERE.parent)]
    import django
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.db import connection, connections, transaction
    from django.utils import timezone as django_timezone
    from scenario_matrix import seed_search_cases

    django.setup()
    from catalog.models import Item
    from search import prepare_bge, reranking

    configured = settings.SEARCH_BGE_MODEL_DIR
    if configured and not all(prepare_bge.matches_pin(Path(configured) / path, size, digest)
                              for path, (size, digest) in prepare_bge.MODEL_FILES.items()):
        raise ValueError("BGE model is missing or modified")
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), host(inet_server_addr()), inet_server_port()")
            if cursor.fetchone() != ("kt_button_eval", "127.0.0.1", db_port):
                raise RuntimeError("PostgreSQL is outside the disposable endpoint")
        call_command("migrate", verbosity=0, interactive=False)
        if configured and reranking.score_passages("tài liệu thử", ["thử xếp hạng tiếng Việt"]) is None:
            raise RuntimeError("Pinned BGE local inference did not warm up")
        done = read_journal(journal, header)
        cases = payload["cases"]
        if [row["index"] for row in done] != [row["id"] for row in cases[:len(done)]]:
            raise ValueError("Checkpoint case sequence does not match the input")
        with transaction.atomic(), journal.open("a", encoding="utf-8", newline="\n") as stream:
            if not done:
                if journal.stat().st_size == 0:
                    stream.write(json_line(header))
                    stream.flush()
            if get_user_model().objects.exists() or Item.objects.exists():
                raise RuntimeError("Expected an empty migrated test database")
            fixed = datetime(2026, 1, 1, tzinfo=timezone.utc)
            with patch.object(django_timezone, "now", return_value=fixed), patch.object(
                Item._meta.get_field("saved_at"), "_get_default", return_value=fixed
            ):
                labels, scopes = seed_search_cases({"items": payload["items"], "cases": cases})
                seed_links(labels, payload["urls"])
            labels = {str(pk): label for pk, label in labels.items()}
            with connection.cursor() as cursor:
                cursor.execute("ANALYZE catalog_item")
                cursor.execute("ANALYZE catalog_source")
            clients = {pk: login(get_user_model().objects.get(pk=pk)) for pk in {s.owner_id for s in scopes.values()}}
            for client in clients.values():
                warmup, _ = get(client, API, {"q": "narwhalwarmup", "limit": DEFAULT_LIMIT})
                if warmup["status"] != 200:
                    raise RuntimeError("Search warmup failed")
            for offset, case in enumerate(cases[len(done):], start=len(done) + 1):
                scope = scopes[case["id"]]
                client = clients[scope.owner_id]
                params = {"q": case["query"], **{name: str(value) for name in SCOPE_FIELDS
                           if (value := getattr(scope, name)) is not None}}
                default = search(client, {**params, "limit": DEFAULT_LIMIT}, labels)
                button = search(client, {**params, "limit": BUTTON_LIMIT, "other_sources": "true"}, labels, button=True)
                if blocked:
                    raise RuntimeError(f"Unexpected external connection attempt during app run: {dict(blocked)}")
                if not default["valid"] or not button["valid"] or any(not row["confirmed"] for row in button["opened"]):
                    raise RuntimeError(f"Invalid search response or item link at case {case['id']}")
                if settings.SEARCH_DEEP_MODEL_DIR and configured and button["ranking"] != "deep_context":
                    raise RuntimeError(f"Deep search fell back at case {case['id']}")
                stream.write(json_line({"index": case["id"], "default": default, "button": button}))
                stream.flush()
                if offset % 25 == 0 or offset == len(cases):
                    print(f"Offline API {offset}/{len(cases)}", flush=True)
            transaction.set_rollback(True)
    finally:
        connections.close_all()


def read_journal(path, header):
    if not path.exists():
        return []
    lines = path.read_bytes().splitlines(keepends=True)
    if lines and not lines[-1].endswith(b"\n"):
        lines.pop()
        path.write_bytes(b"".join(lines))
    if not lines:
        return []
    if json.loads(lines[0]) != header:
        raise ValueError("Checkpoint does not belong to this app revision, model and selected cases")
    return [json.loads(line) for line in lines[1:]]


def group_metrics(rows):
    metrics = {"cases": len(rows), "button_shown": sum(bool(row["button"]["ids"]) for row in rows),
               "deep_context_shown": sum(bool(row["deep_context"]) for row in rows)}
    for depth in (1, 3, 5):
        lanes = {name: {row["id"] for row in rows if set(row["accept"]).intersection(page(row)[:depth])}
                 for name, page in (("button", lambda row: row["button"]["ids"]),
                                    ("default", lambda row: row["default"]["ids"]),
                                    ("deep_context", lambda row: row["deep_context"]))}
        metrics[f"top{depth}"] = {name: len(ids) for name, ids in lanes.items()}
        actual, baseline = lanes["button"], lanes["deep_context"]
        metrics[f"top{depth}"].update(gained_ids=sorted(actual - baseline), lost_ids=sorted(baseline - actual))
    return metrics


def latency(values):
    values = sorted(values)
    return {"n": len(values), "median": round(median(values), 3) if values else None,
            "p95": values[ceil(0.95 * len(values)) - 1] if values else None}


def grade(cases, defaults, deep, results):
    fields = ("ids", "hits", "ranking", "match_kind", "can_expand", "next_cursor")
    rows = []
    exact = "hits" in next(iter(defaults.values()))["default"]
    for case, measured in zip(cases, results, strict=True):
        index, case = case
        if index != measured["index"]:
            raise ValueError("Wrong row order")
        key = case["id"]
        observed, baseline = measured["default"], defaults[key]["default"]
        rows.append({**measured, "id": key, "kind": case["kind"], "accept": case["accept"],
                     "deep_context": deep[key]["pages"]["deep_context"],
                     "default_top5_match": observed["ids"][:5] == baseline["ids"][:5],
                     "default_different_fields": [field for field in fields if observed.get(field) != baseline[field]]
                     if exact else None})
    groups = {"with_source": [row for row in rows if row["accept"]],
              "answer_no": [row for row in rows if row["kind"] == "no"],
              "withheld": [row for row in rows if not row["accept"]]}
    summary = {name: group_metrics(group) for name, group in groups.items()}
    summary.update(cases=len(rows), default_top5_equal=sum(row["default_top5_match"] for row in rows),
                   default_exact_equal=sum(not row["default_different_fields"] for row in rows) if exact else None,
                   default_changed_ids=[row["id"] for row in rows if (row["default_different_fields"]
                                        if exact else not row["default_top5_match"])],
                   invalid_button_ids=[row["id"] for row in rows if not row["button"]["valid"]],
                   invalid_default_ids=[row["id"] for row in rows if not row["default"]["valid"]],
                   unopenable_ids=[row["id"] for row in rows if any(
                       not opened["confirmed"] for opened in row["button"].get("opened", []))],
                   items_opened=sum(opened["confirmed"] for row in rows for opened in row["button"].get("opened", [])),
                   button_rankings=dict(Counter(row["button"].get("ranking", "failed") for row in rows)))
    summary["latency_ms"] = {name: latency(row[name]["latency_ms"] for row in rows) for name in ("default", "button")}
    summary["latency_ms"]["open_item"] = latency(
        opened["latency_ms"] for row in rows for opened in row["button"].get("opened", []))
    return summary, rows


def run(args):
    from source_context import build, items_sha256

    corpus = checked(args.corpus, CORPUS_SHA)
    if corpus["version"] != "public-vi-1000-v1" or len(corpus["cases"]) != 1000 or len(corpus["items"]) != 940:
        raise ValueError("Expected the published 1000-question corpus")
    defaults, deep, default_digest, default_mode = load_baselines(args.default_baseline, args.deep_baseline)
    if defaults.keys() != deep.keys() or deep.keys() != keyed(corpus["cases"]).keys():
        raise ValueError("Baseline case coverage does not match the corpus")
    cases = list(enumerate(corpus["cases"]))[args.start:args.start + args.take]
    if len(cases) != args.take:
        raise ValueError("Requested case range exceeds the public corpus")
    context = build(corpus["items"], args.raw_dir)
    urls = {row["id"]: row["source_url"] for row in context["rows"] if row["source_url"]}
    print(f"Prepared {len(cases)} requests with {len(urls)} pinned public source URLs", flush=True)
    payload = {"items": corpus["items"], "urls": urls, "cases": [
        {"id": index, "query": case["query"], "filters": case.get("filters", {})} for index, case in cases]}
    app_hash = backend_digest(BACKEND)
    kernel_guard = os.name == "nt" and not args.python_audit_only
    header = {"corpus_sha256": CORPUS_SHA, "saved_default_sha256": default_digest, "default_baseline_mode": default_mode,
              "deep_context_sha256": DEEP_SHA,
              "runner_sha256": sha(Path(__file__)), "source_mapper_sha256": sha(HERE / "source_context.py"),
              "app_commit": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
              "app_sha256": app_hash,
              "source_summary": context["summary"], "source_items_sha256": items_sha256(corpus["items"]),
              "start": args.start, "take": args.take, "loopback": "127.0.0.1:disposable PostgreSQL port only",
              "network_guard": ("Windows kernel AppContainer with zero capabilities and a dedicated WinSock handoff to "
                                "disposable PostgreSQL; Python socket/DNS/subprocess audit" if kernel_guard else
                                "Python socket/DNS/subprocess audit; native libpq configured with a fixed localhost endpoint"),
              "transport": "Django authenticated test client incl. middleware, router, database and item detail endpoint",
              "model_mode": "lexical" if args.lexical else "pinned BGE", "model_settings": args.model_env}
    if kernel_guard:
        header["lowbox_sha256"] = sha(HERE / "offline_button_lowbox.py")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    journal = args.out.with_suffix(".partial.jsonl").resolve()
    with (TemporaryDirectory(prefix="kt-offline-button-", dir=args.stage_dir) as directory,
          TemporaryDirectory(prefix="kt-offline-db-", dir=args.stage_dir) as db_directory):
        temp = Path(directory)
        data_path, header_path = temp / "retrieval-input.json", temp / "header.json"
        write(data_path, payload)
        write(header_path, header)
        with disposable_database(args.pg_bin, Path(db_directory)) as db:
            env = {**isolated_env(), **db, **dict(args.model_env), "DJANGO_SETTINGS_MODULE": "config.settings",
                   "DJANGO_SECRET_KEY": secrets.token_urlsafe(32), "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1",
                   "SEARCH_BGE_MODEL_DIR": "" if args.lexical else str(args.model_dir.resolve()),
                   "SEARCH_QUOTE_EVIDENCE_ENABLED": "0", "SEARCH_MEMORY_CANDIDATES": "0",
                   "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
                   "TOKENIZERS_PARALLELISM": "false", "PYTHONUTF8": "1"}
            if kernel_guard:
                run_appcontainer(args, db, env, (temp, data_path, journal, header_path), app_hash)
            else:
                subprocess.run([sys.executable, "-B", "-u", __file__, "--worker", str(data_path), str(journal),
                                str(header_path)], env=env, cwd=ROOT, check=True)
    summary, rows = grade(cases, defaults, deep, read_journal(journal, header))
    write(args.out, {**header, "summary": summary, "rows": rows})
    print(json.dumps(summary, default=str), flush=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        if log := os.getenv("KT_ISOLATED_WORKER_LOG"):
            sys.stdout = sys.stderr = open(log, "w", encoding="utf-8", buffering=1)
        try:
            app_worker(*map(Path, sys.argv[2:]))
        except Exception:
            if not log:
                raise
            import traceback
            traceback.print_exc()
            raise SystemExit(1)
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=WORK / "public-qa-1000/corpus.json")
    parser.add_argument("--raw-dir", type=Path, default=WORK / "public-qa-1000/input")
    parser.add_argument("--default-baseline", type=Path, default=WORK / "public-qa-1000/app-results.json")
    parser.add_argument("--deep-baseline", type=Path, default=WORK / "query-only-1000/context-pages-1000.json")
    parser.add_argument("--pg-bin", type=Path, default=Path("C:/Program Files/PostgreSQL/18/bin"))
    parser.add_argument("--stage-dir", type=Path, help="Parent directory for disposable runtime and PostgreSQL files")
    parser.add_argument("--python-audit-only", action="store_true", help="Use the weaker Python-only smoke guard")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--start", type=int, default=0, choices=range(1000), metavar="OFFSET")
    parser.add_argument("--take", type=int, default=1000, choices=range(1, 1001), metavar="N")
    parser.add_argument("--lexical", action="store_true")
    parser.add_argument("--model-dir", type=Path, default=Path(os.environ.get("LOCALAPPDATA", Path.home()))
                        / "KhoTriThuc/models/bge-reranker-v2-m3")
    parser.add_argument("--model-env", action="append", default=[], metavar="SEARCH_NAME=VALUE")
    args = parser.parse_args()
    args.model_env = [value.split("=", 1) for value in args.model_env]
    if any(len(pair) != 2 or not pair[0].startswith("SEARCH_") for pair in args.model_env):
        parser.error("--model-env expects SEARCH_NAME=VALUE")
    run(args)


if __name__ == "__main__":
    main()
