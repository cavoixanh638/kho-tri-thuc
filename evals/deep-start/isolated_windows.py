"""Stage G05 once. Use a fresh network-isolated token for each Windows process."""

from contextlib import contextmanager
from pathlib import Path
import shutil
import socket
import sys
from time import monotonic

import offline_button as offline


@contextmanager
def isolated_runner(work, args, app_digest):
    from offline_button_lowbox import IsolatedProcess, private_profile

    here = Path(__file__).resolve().parent
    with private_profile(work) as sid:
        runtime = work / "runtime"
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "site-packages", "tcl", "test", "Tools")
        shutil.copytree(sys.base_prefix, runtime, ignore=ignore)
        packages = "Lib/site-packages"
        shutil.copytree(Path(sys.prefix) / packages, runtime / packages,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        repo = work / "repo"
        backend = repo / "apps/backend"
        shutil.copytree(offline.BACKEND, backend, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".env*"))
        if offline.backend_digest(backend) != app_digest:
            raise RuntimeError("Backend changed while staging the isolated runtime")
        for folder, files in (
            (here, ["benchmark.py", "protocol.py"]),
            (offline.HERE, ["offline_button.py", "offline_button_lowbox.py"]),
            (offline.HERE.parent, ["scenario_matrix.py", "evaluate.py"]),
        ):
            destination = repo / folder.relative_to(offline.ROOT)
            destination.mkdir(parents=True, exist_ok=True)
            for name in files:
                shutil.copyfile(folder / name, destination / name)
        if not args.fallback_only:
            from search.deep_assets import model_files, verify_model_files
            from search.prepare_bge import MODEL_FILES, matches_pin

            encoder, reranker = work / "encoder", work / "reranker"
            encoder.mkdir()
            for path in model_files(args.model_dir, None, None):
                shutil.copyfile(path, encoder / path.name)
            verify_model_files(model_files(encoder, None, None))
            for name, (size, pin) in MODEL_FILES.items():
                target = reranker / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(args.reranker_dir / name, target)
                if not matches_pin(target, size, pin):
                    raise RuntimeError("Reranker changed while staging the isolated runtime")

        def launch(env, cfg, result, arm, checkpoint):
            folder = work / (cfg.stem + "-process")
            folder.mkdir()
            log = folder / "worker.log"
            if arm != "fallback":
                env.update(SEARCH_BGE_MODEL_DIR=str(reranker), SEARCH_DEEP_MODEL_DIR=str(encoder))
            env.update(KT_ISOLATED_DIR=str(folder), KT_ISOLATED_WORKER_LOG=str(log))
            for key in ("TEMP", "TMP", "TMPDIR", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA"):
                env[key] = str(folder)
            program = runtime / "python.exe"
            command = ("-B", "-u", repo / "evals/deep-start/benchmark.py", "--worker", cfg, result)
            with socket.socket(socket.AF_INET6) as probe:
                probe.bind(("::1", 0))
                probe.listen(2)
                with socket.create_connection(probe.getsockname()[:2], timeout=2):
                    probe.accept()[0].close()
                env["KT_ISOLATED_PROBE_V6"] = str(probe.getsockname()[1])
                with IsolatedProcess(sid, program, command, repo, env) as child:
                    _monitor(child, folder, int(env["POSTGRES_PORT"]), log, args.timeout, checkpoint)
        yield launch


def _monitor(child, folder, port, log, timeout, checkpoint):
    """Allow only the single-purpose PostgreSQL socket supplied by the parent."""
    offset = index = 0
    mirrored = checkpoint[0].stat().st_size if checkpoint and checkpoint[0].exists() else 0
    shared = None
    deadline = monotonic() + timeout
    try:
        while (status := child.wait(0.05)) is None:
            if monotonic() > deadline:
                raise TimeoutError("G05 process exceeded the configured limit")
            if shared is None:
                shared = offline.offer_db_socket(folder, index, port, child.pid)
            elif not offline.packet(folder, index, "share").exists():
                shared.close()
                shared = None
                index += 1
            offset = offline.read_output_chunk(log, offset)
            if checkpoint and checkpoint[0].exists() and checkpoint[0].stat().st_size > mirrored:
                mirrored = offline.sync_journal(*checkpoint, mirrored)
        offline.read_output_chunk(log, offset)
        if checkpoint:
            offline.sync_journal(*checkpoint, mirrored)
        if status:
            raise RuntimeError(f"Windows AppContainer stopped with exit status {status}")
    finally:
        if shared is not None:
            shared.close()
