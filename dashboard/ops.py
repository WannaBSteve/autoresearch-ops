#!/usr/bin/env python3
"""Small, read-only web view over an external research-ops state directory."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import product
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import threading

try:
    from .nirvana_research import fetch_research
except ImportError:  # direct `python dashboard/ops.py`
    from nirvana_research import fetch_research


SCHEMA_VERSION = 1
IDENTIFIER = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,99}$")
STATUSES = {"planned", "running", "succeeded", "failed", "cancelled", "unknown"}
AGENT_STATUSES = {"active", "idle", "blocked", "done", "unknown"}
MAX_RECORD_BYTES = 256 * 1024
MAX_RECORDS = 2000
STATIC = Path(__file__).resolve().parent / "static"


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_id(value: str) -> str:
    if not IDENTIFIER.fullmatch(value):
        raise ValueError("IDs must use 1-100 letters, digits, dots, underscores, or hyphens")
    return value


def write_record(state_dir: Path, kind: str, record: dict) -> None:
    if kind not in {"runs", "agents", "resources", "sources", "studies", "traces"}:
        raise ValueError("unknown record kind")
    identifier = safe_id(record["id"])
    directory = state_dir / kind
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{identifier}.json"
    temporary = directory / f".{identifier}.{os.getpid()}.tmp"
    encoded = json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    if len(encoded) > MAX_RECORD_BYTES:
        raise ValueError("record is too large")
    try:
        with temporary.open("xb") as stream:
            stream.write(encoded)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def read_records(state_dir: Path, kind: str) -> tuple[list[dict], list[str]]:
    directory = state_dir / kind
    records: list[dict] = []
    errors: list[str] = []
    if not directory.is_dir():
        return records, errors
    for path in sorted(directory.glob("*.json"))[:MAX_RECORDS]:
        try:
            if path.is_symlink() or path.stat().st_size > MAX_RECORD_BYTES:
                raise ValueError("symlink or oversized record")
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or safe_id(data.get("id", "")) != path.stem:
                raise ValueError("record id does not match filename")
            records.append(data)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{kind}/{path.name}: {exc}")
    return records, errors


def snapshot(state_dir: Path) -> dict:
    result = {"schema_version": SCHEMA_VERSION, "generated_at": now()}
    errors: list[str] = []
    for kind in ("runs", "agents", "resources", "sources", "studies"):
        result[kind], problems = read_records(state_dir, kind)
        errors.extend(problems)
    result["errors"] = errors
    return result


def nirvana_watch_config(state_dir: Path) -> dict[str, str]:
    """Load host-local observer settings; environment variables override them."""
    config_path = state_dir / "nirvana-observer.json"
    config: dict[str, str] = {}
    if config_path.exists():
        if config_path.is_symlink() or config_path.stat().st_size > 8192:
            raise ValueError("Nirvana observer config must be a small regular file")
        loaded = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("Nirvana observer config must be a JSON object")
        for key in ("ssh_alias", "repo", "run_dir", "prefix", "task_id", "remote_python"):
            value = loaded.get(key, "")
            if not isinstance(value, str):
                raise ValueError(f"Nirvana observer {key} must be a string")
            config[key] = value
    for key, env_name in (("ssh_alias", "OPS_NIRVANA_SSH"),
                          ("repo", "OPS_NIRVANA_REPO"),
                          ("run_dir", "OPS_NIRVANA_RUN_DIR"),
                          ("prefix", "OPS_NIRVANA_PREFIX"),
                          ("task_id", "OPS_NIRVANA_TASK_ID"),
                          ("remote_python", "OPS_NIRVANA_PYTHON")):
        if os.environ.get(env_name):
            config[key] = os.environ[env_name]
    required = ("ssh_alias", "repo", "run_dir", "prefix")
    if any(not config.get(key) for key in required):
        raise ValueError("set Nirvana observer config or OPS_NIRVANA_SSH/REPO/RUN_DIR/PREFIX")
    config["task_id"] = config.get("task_id", "")
    config["remote_python"] = config.get("remote_python") or "/workspaces/venvs/one-step-forward/bin/python"
    return config


REMOTE_PROBE = r'''
import json, os, pathlib, re, subprocess, sys, time
repo = pathlib.Path(sys.argv[1]).resolve()
run = (repo / sys.argv[2]).resolve()
prefix = sys.argv[3]
if not run.is_relative_to(repo) or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", prefix):
    raise SystemExit("invalid run path or prefix")
if prefix == "latest":
    stages = [p for p in run.glob("*.stage") if p.is_file() and not p.name.endswith(".eval.stage")]
    if stages: prefix = max(stages, key=lambda p: p.stat().st_mtime).name[:-6]
def text(path, cap=16384):
    if not path.is_file(): return ""
    with path.open("rb") as f:
        f.seek(max(0, path.stat().st_size-cap))
        return f.read().decode("utf-8", "replace")
stage_file = run / (prefix + ".stage")
stage = text(stage_file, 1024).strip()
pid_text = text(run / (prefix + ".pid"), 64).strip()
pid = int(pid_text) if pid_text.isdigit() else None
alive = bool(pid and pathlib.Path("/proc", str(pid)).exists())
log_names = {
    "testing": "tests", "collecting_source": "source", "building_replay": "replay",
    "acquiring": "frontiers", "building_data": "data", "training": "train",
    "evaluating_seen": "seen", "selecting": "selection",
}
log_kind = log_names.get(stage, "runner")
log = run / (prefix + "." + log_kind + ".log")
if not log.exists(): log = run / (prefix + ".runner.log")
if stage == "failed":
    nonempty = [p for p in run.glob(prefix + ".*.log") if p.is_file() and p.stat().st_size]
    if nonempty: log = max(nonempty, key=lambda p: p.stat().st_mtime)
manifest = run / (prefix + "_frontiers") / "manifest.json"
groups = run / (prefix + "_frontiers") / "groups.jsonl"
progress = {}
if groups.is_file():
    progress["groups_bytes"] = groups.stat().st_size
    if groups.stat().st_size < 100000000:
        with groups.open("rb") as f: progress["groups_count"] = sum(1 for _ in f)
if manifest.is_file(): progress["frontiers_manifest_present"] = True
ppu_path = pathlib.Path("/usr/local/PPU_SDK/ppu-smi/bin/ppu-smi")
ppu = subprocess.run([str(ppu_path)], capture_output=True, text=True, timeout=8).stdout if ppu_path.is_file() else ""
gpus = []
current = None
for line in ppu.splitlines():
    match = re.search(r"\|\s*(\d+)\s+PPU-", line)
    if match:
        current = int(match.group(1))
        continue
    if current is not None:
        mem = re.search(r"(\d+)MiB\s*/\s*(\d+)MiB", line)
        util = re.search(r"(\d+)%\s+Default", line)
        if mem:
            gpus.append({"index":current,"used_mib":int(mem.group(1)),"total_mib":int(mem.group(2)),"util_percent":int(util.group(1)) if util else None})
            current = None
status = "succeeded" if stage.startswith("completed") else "failed" if stage == "failed" else "running" if alive else "unknown"
log_tail = text(log)
reason = next((line.strip() for line in reversed(log_tail.splitlines()) if line.strip()), "") if status == "failed" else ""
config = run / (prefix + "_frontiers") / "config.json"
if not config.exists(): config = repo / "bin/run_nirvana_alfworld.sh"
result = run / (prefix + ".selection.json")
config_preview = text(config, 8192)
metadata = {}
if config.suffix == ".json":
    try: metadata = json.loads(config_preview)
    except json.JSONDecodeError: pass
if not isinstance(metadata, dict): metadata = {}
print(json.dumps({"prefix":prefix,"missing":not stage_file.is_file(),
 "stage":stage,"status":status,"pid":pid,"pid_alive":alive,
 "stage_updated_at":stage_file.stat().st_mtime if stage_file.exists() else None,
 "log_path":str(log),"log_tail":log_tail,"reason":reason,
 "result_path":str(result),"result_exists":result.exists(),
 "config_path":str(config),"config_preview":config_preview,
 "model":metadata.get("student_name", "unknown"),
 "preset":metadata.get("protocol", "unknown"),"progress":progress,
 "gpus":gpus,"remote_time":time.time()}))
'''


def observe_nirvana(state_dir: Path, ssh_alias: str, repo: str, run_dir: str,
                    prefix: str, task_id: str = "",
                    remote_python: str = "/workspaces/venvs/one-step-forward/bin/python") -> dict:
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", ssh_alias):
        raise ValueError("SSH alias contains unsupported characters")
    safe_id(prefix)
    if not remote_python.startswith("/") or not re.fullmatch(r"/[A-Za-z0-9/._-]+", remote_python):
        raise ValueError("remote Python must be an absolute executable path")
    remote_command = " ".join(shlex.quote(part) for part in
                              (remote_python, "-c", REMOTE_PROBE, repo, run_dir, prefix))
    try:
        completed = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=7", ssh_alias,
             remote_command], capture_output=True, text=True, timeout=25, check=False)
    except subprocess.TimeoutExpired as exc:
        write_record(state_dir, "sources", {"id": "nirvana", "status": "unreachable",
                     "observed_at": now(), "error": "SSH probe timed out after 25 seconds"})
        raise RuntimeError("Nirvana SSH probe timed out") from exc
    observed_at = now()
    if completed.returncode or not completed.stdout.strip():
        error = (completed.stderr or completed.stdout).strip()[-1000:]
        write_record(state_dir, "sources", {"id": "nirvana", "status": "unreachable",
                     "observed_at": observed_at, "error": error})
        raise RuntimeError(f"Nirvana probe failed: {error}")
    data = json.loads(completed.stdout)
    actual_prefix = safe_id(data.get("prefix", prefix))
    if data.get("missing"):
        write_record(state_dir, "sources", {"id": "nirvana", "status": "run_missing",
                     "observed_at": observed_at,
                     "error": f"No stage file found for {actual_prefix}; older run records were preserved."})
        return {"id": actual_prefix, "status": "unknown", "stage": "run_missing",
                "observed_at": observed_at}
    run = {
        "id": actual_prefix, "project": "nirvana", "rq": "ALFWorld",
        "model": data.get("model", "unknown"), "preset": data.get("preset", "unknown"),
        "benchmark": "ALFWorld", "status": data["status"],
        "stage": data["stage"] or "unknown", "host": ssh_alias,
        "observed_at": observed_at, "stage_updated_at": data["stage_updated_at"],
        "pid": data["pid"], "pid_alive": data["pid_alive"],
        "config_path": data["config_path"], "config_preview": data.get("config_preview", ""),
        "log_path": data["log_path"],
        "result_path": data["result_path"], "result_exists": data.get("result_exists", False),
        "log_tail": data["log_tail"],
        "progress": data["progress"], "task_id": task_id,
        "reason": data.get("reason", "") if data["status"] == "failed" else "",
    }
    write_record(state_dir, "runs", run)
    old_resources, _ = read_records(state_dir, "resources")
    prior = next((item for item in old_resources if item["id"] == "nirvana-ppu"), {})
    samples = prior.get("samples", [])[-59:]
    samples.append({"at": observed_at,
                    "gpus": [{"index": gpu["index"], "util_percent": gpu["util_percent"]}
                             for gpu in data["gpus"]]})
    write_record(state_dir, "resources", {"id": "nirvana-ppu", "project": "nirvana",
                 "host": ssh_alias, "observed_at": observed_at, "gpus": data["gpus"],
                 "samples": samples})
    write_record(state_dir, "sources", {"id": "nirvana", "status": "connected",
                 "observed_at": observed_at, "error": ""})
    try:
        evidence = fetch_research(ssh_alias, remote_python, repo, run_dir, actual_prefix)
        study = evidence["study"]
        study["observed_at"] = observed_at
        write_record(state_dir, "studies", study)
        for trace in evidence["traces"]:
            trace["observed_at"] = observed_at
            write_record(state_dir, "traces", trace)
    except (RuntimeError, OSError, ValueError, KeyError, json.JSONDecodeError,
            subprocess.TimeoutExpired) as exc:
        # Operational status remains valid even when richer artifacts are unavailable.
        print(f"Nirvana research evidence unavailable: {exc}", flush=True)
    return run


def watch_nirvana(state_dir: Path, config: dict[str, str], poll_seconds: int) -> None:
    while True:
        try:
            run = observe_nirvana(state_dir, config["ssh_alias"], config["repo"],
                                  config["run_dir"], config["prefix"],
                                  task_id=config["task_id"],
                                  remote_python=config["remote_python"])
            print(f"Nirvana observer: {run['id']} {run['status']} ({run['stage']})", flush=True)
        except (RuntimeError, OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Nirvana observer: {exc}", flush=True)
        threading.Event().wait(poll_seconds)


class Handler(BaseHTTPRequestHandler):
    state_dir: Path

    def do_GET(self) -> None:
        if self.headers.get("Host", "").split(":")[0] not in {"127.0.0.1", "localhost"}:
            self.send_error(403, "localhost only")
            return
        route = self.path.split("?", 1)[0]
        if route == "/api/snapshot":
            body = json.dumps(snapshot(self.state_dir), ensure_ascii=False).encode("utf-8")
            mime = "application/json; charset=utf-8"
        elif route.startswith("/api/trace/"):
            identifier = route.removeprefix("/api/trace/")
            try:
                safe_id(identifier)
                records, errors = read_records(self.state_dir, "traces")
                trace = next((item for item in records if item["id"] == identifier), None)
                if trace is None or errors:
                    self.send_error(404)
                    return
                body = json.dumps(trace, ensure_ascii=False).encode("utf-8")
                mime = "application/json; charset=utf-8"
            except ValueError:
                self.send_error(404)
                return
        else:
            files = {"/": ("index.html", "text/html; charset=utf-8"),
                     "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                     "/style.css": ("style.css", "text/css; charset=utf-8"),
                     "/favicon.svg": ("favicon.svg", "image/svg+xml")}
            if route not in files:
                self.send_error(404)
                return
            filename, mime = files[route]
            body = (STATIC / filename).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        print("dashboard:", format % args)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=Path.home() / ".local/state/autoresearch-ops")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="serve a localhost-only dashboard")
    serve.add_argument("--bind", default="127.0.0.1", choices=("127.0.0.1", "0.0.0.0"))
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--watch-nirvana", action="store_true")
    serve.add_argument("--poll-seconds", type=int, default=30)
    watch = sub.add_parser("watch-nirvana", help="collect Nirvana status on the host for a Dockerized viewer")
    watch.add_argument("--poll-seconds", type=int, default=30)
    for name in ("observe-nirvana",):
        probe = sub.add_parser(name, help="read an existing Nirvana run over SSH")
        probe.add_argument("--ssh-alias", required=True)
        probe.add_argument("--repo", required=True)
        probe.add_argument("--run-dir", required=True)
        probe.add_argument("--prefix", required=True)
        probe.add_argument("--task-id", default="")
        probe.add_argument("--remote-python", default="/workspaces/venvs/one-step-forward/bin/python")
    run = sub.add_parser("record-run", help="record a small run status, never artifacts")
    for name in ("id", "model", "preset", "benchmark", "status"):
        run.add_argument("--" + name, required=True)
    for name in ("project", "rq", "stage", "host", "reason", "config-path", "log-path", "result-path", "log-tail-file", "config-preview-file", "observed-at"):
        run.add_argument("--" + name, default="")
    matrix = sub.add_parser("plan-matrix", help="create planned records from a small JSON matrix specification")
    matrix.add_argument("--spec", type=Path, required=True)
    agent = sub.add_parser("record-agent", help="record one agent heartbeat or decision request")
    for name in ("id", "name", "status"):
        agent.add_argument("--" + name, required=True)
    for name in ("task", "decision", "task-id", "project"):
        agent.add_argument("--" + name, default="")
    args = parser.parse_args()
    state_dir = args.state_dir.expanduser().resolve()
    if args.command == "record-run":
        if args.status not in STATUSES:
            parser.error("invalid run status")
        record = {key: getattr(args, key) for key in
                  ("id", "model", "preset", "benchmark", "status", "project", "rq", "stage", "host", "reason")}
        record.update({"config_path": args.config_path, "log_path": args.log_path,
                       "result_path": args.result_path, "observed_at": args.observed_at or now()})
        if args.log_tail_file:
            path = Path(args.log_tail_file).expanduser()
            with path.open("rb") as stream:
                stream.seek(max(0, path.stat().st_size - 16384))
                record["log_tail"] = stream.read().decode("utf-8", "replace")
        if args.config_preview_file:
            path = Path(args.config_preview_file).expanduser()
            with path.open("rb") as stream:
                record["config_preview"] = stream.read(8192).decode("utf-8", "replace")
        write_record(state_dir, "runs", record)
        print(f"recorded run {args.id}")
    elif args.command == "plan-matrix":
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        project_name = safe_id(spec["project"])
        axes = [spec[key] for key in ("models", "presets", "benchmarks")]
        if any(not isinstance(axis, list) or not axis or len(axis) > 100 or
               any(not isinstance(value, str) or not value.strip() for value in axis)
               for axis in axes):
            parser.error("each matrix axis needs 1-100 non-empty strings")
        combinations = len(axes[0]) * len(axes[1]) * len(axes[2])
        if combinations > MAX_RECORDS:
            parser.error("matrix exceeds 2000 combinations")
        created = 0
        for model, preset, benchmark in product(*axes):
            raw = f"{project_name}|{model}|{preset}|{benchmark}"
            slug = re.sub(r"[^a-zA-Z0-9]+", "-", f"{model}-{preset}-{benchmark}").strip("-").lower()[:55] or "combo"
            identifier = f"{project_name[:20]}-{slug}-{hashlib.sha256(raw.encode()).hexdigest()[:10]}"
            if (state_dir / "runs" / f"{identifier}.json").exists():
                continue
            write_record(state_dir, "runs", {"id": identifier, "project": project_name,
                         "rq": spec.get("rq", ""), "model": model, "preset": preset,
                         "benchmark": benchmark, "status": "planned", "stage": "",
                         "host": "", "reason": "", "config_path": "", "log_path": "",
                         "result_path": "", "observed_at": now()})
            created += 1
        print(f"created {created} planned runs; skipped {combinations - created} existing")
    elif args.command == "record-agent":
        if args.status not in AGENT_STATUSES:
            parser.error("invalid agent status")
        write_record(state_dir, "agents", {"id": args.id, "name": args.name,
                     "status": args.status, "task": args.task, "decision": args.decision,
                     "task_id": args.task_id, "project": args.project, "observed_at": now()})
        print(f"recorded agent {args.id}")
    elif args.command == "observe-nirvana":
        run = observe_nirvana(state_dir, args.ssh_alias, args.repo, args.run_dir,
                              args.prefix, args.task_id, args.remote_python)
        print(json.dumps({key: run[key] for key in ("id", "status", "stage", "observed_at")}, ensure_ascii=False))
    elif args.command == "watch-nirvana":
        if args.poll_seconds < 10:
            parser.error("poll interval must be at least 10 seconds")
        try:
            config = nirvana_watch_config(state_dir)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            parser.error(str(exc))
        try:
            watch_nirvana(state_dir, config, args.poll_seconds)
        except KeyboardInterrupt:
            pass
    elif args.command == "serve":
        if args.port < 1 or args.port > 65535:
            parser.error("port must be 1-65535")
        if args.bind == "0.0.0.0" and os.environ.get("OPS_IN_CONTAINER") != "1":
            parser.error("0.0.0.0 is allowed only inside the loopback-published dashboard container")
        if args.poll_seconds < 10:
            parser.error("poll interval must be at least 10 seconds")
        Handler.state_dir = state_dir
        if args.watch_nirvana:
            try:
                config = nirvana_watch_config(state_dir)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                parser.error(str(exc))
            threading.Thread(target=watch_nirvana, args=(state_dir, config, args.poll_seconds),
                             daemon=True).start()
        server = ThreadingHTTPServer((args.bind, args.port), Handler)
        print(f"Local dashboard: http://127.0.0.1:{args.port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()


if __name__ == "__main__":
    main()
