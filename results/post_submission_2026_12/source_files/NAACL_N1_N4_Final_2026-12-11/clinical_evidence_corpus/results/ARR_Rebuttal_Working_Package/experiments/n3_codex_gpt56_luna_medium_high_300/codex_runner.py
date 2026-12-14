"""Offline-first Codex comparison for the frozen N3 direct-API prompts.

No model call is made by --prepare, --validate, or --status. --run requires
an explicit environment gate and stores one terminal record per planned slot.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
API_DIR = ROOT.parent / "n3_source_mapping_grouping_api_300"
API_RUNNER = API_DIR / "n3_runner.py"
FROZEN = ROOT / "prepared_inputs.json"
RESULTS = ROOT / "results_codex"
MODEL = "gpt-5.6-luna"
EFFORTS = ("medium", "high")  # API-matched; low is not medium.
TOOL_TYPES = {"command_execution", "file_change", "mcp_tool_call",
              "web_search", "web_search_call", "dynamic_tool_call", "collab_tool_call"}

spec = importlib.util.spec_from_file_location("n3_api_frozen", API_RUNNER)
if spec is None or spec.loader is None:
    raise RuntimeError("N3 API runner is unavailable")
n3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(n3)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical(data: object) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def prepared() -> dict:
    n3.verify()
    manifest = read(n3.MANIFEST)
    rows = []
    for source in manifest["conditions"]:
        model_input, prompt = n3.render_prompt(source)
        schema = n3.base.read_json(n3.SOURCE_BUNDLE / source["schema_file"])
        strict_schema = n3.base.transport_schema(schema)
        rows.append({"logical_id": source["logical_id"], "family": source["family"],
                     "role": source["role"], "arm": source["arm"],
                     "model_input": model_input, "prompt": prompt,
                     "prompt_sha256": sha(prompt.encode("utf-8")),
                     "schema": schema, "schema_sha256": sha(canonical(schema)),
                     "strict_schema": strict_schema,
                     "strict_schema_sha256": sha(canonical(strict_schema))})
    return {"model": MODEL, "efforts": list(EFFORTS), "repetitions": 5,
            "api_manifest_sha256": sha(n3.MANIFEST.read_bytes()),
            "api_runner_sha256": sha(API_RUNNER.read_bytes()),
            "inputs": rows}


def validate() -> dict:
    if not FROZEN.exists():
        raise RuntimeError("Run --prepare first; no model calls will be made")
    saved = read(FROZEN)
    if saved != prepared():
        raise ValueError("Codex inputs no longer match the frozen API prompts; stop")
    if len(saved["inputs"]) != 30 or len({r["logical_id"] for r in saved["inputs"]}) != 30:
        raise ValueError("Expected 30 distinct logical inputs")
    for row in saved["inputs"]:
        if sha(row["prompt"].encode("utf-8")) != row["prompt_sha256"]:
            raise ValueError("Prompt hash mismatch: " + row["logical_id"])
        if sha(canonical(row["strict_schema"])) != row["strict_schema_sha256"]:
            raise ValueError("Schema hash mismatch: " + row["logical_id"])
    print("CODEX_N3_VALID=PASS logical_inputs=30 calls_per_effort=150 total=300 model_calls=0")
    return saved


def slot_id(effort: str, row: dict, rep: int) -> str:
    return f"{effort}__{row['logical_id']}__r{rep:02}"


def slots(bundle: dict, effort: str):
    for selected in (EFFORTS if effort == "both" else (effort,)):
        for row in bundle["inputs"]:
            for rep in range(1, 6):
                yield selected, row, rep


def terminal_paths() -> dict[str, Path]:
    files = list((RESULTS / "slots").glob("*.json")) if (RESULTS / "slots").exists() else []
    return {path.stem: path for path in files}


def status(bundle: dict) -> None:
    selected = ("high",) if RESULTS.name == "results_codex_high" else EFFORTS
    expected = {slot_id(e, r, rep) for e, r, rep in slots(bundle, "high" if len(selected) == 1 else "both")}
    existing = terminal_paths()
    if set(existing) - expected:
        raise ValueError("Unexpected result slot(s): " + str(sorted(set(existing) - expected)[:3]))
    counts: dict[str, dict[str, int]] = {}
    for effort in selected:
        rows = [read(path) for sid, path in existing.items() if sid.startswith(effort + "__")]
        counts[effort] = {key: sum(row["status"] == key for row in rows)
                          for key in ("valid", "invalid", "error")}
        counts[effort]["recorded"] = len(rows)
    print(f"CODEX_N3_PROGRESS={len(existing)}/{len(expected)} {counts} pending={len(expected)-len(existing)}")


def call(executable: str, effort: str, row: dict, timeout: int) -> dict:
    with tempfile.TemporaryDirectory(prefix="n3-codex-") as temporary:
        workspace = Path(temporary)
        schema_path = workspace / "output.schema.json"
        output_path = workspace / "final.json"
        schema_path.write_text(json.dumps(row["strict_schema"], ensure_ascii=False), encoding="utf-8")
        command = [executable, "exec", "--ephemeral", "--skip-git-repo-check",
                   "--ignore-user-config", "--ignore-rules", "--sandbox", "read-only",
                   "--model", MODEL, "--config", f'model_reasoning_effort="{effort}"',
                   "--config", 'approval_policy="never"', "--json", "--output-schema",
                   str(schema_path), "--output-last-message", str(output_path), "-"]
        environment = os.environ.copy()
        environment.pop("OPENAI_API_KEY", None)
        try:
            process = subprocess.run(command, input=row["prompt"], cwd=workspace,
                                     env=environment, capture_output=True, text=True,
                                     encoding="utf-8", errors="replace", timeout=timeout)
            stdout, stderr, code = process.stdout, process.stderr, process.returncode
        except subprocess.TimeoutExpired as exc:
            stdout = (exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            stderr = "TIMEOUT " + str(exc)
            code = -1
        raw = output_path.read_text(encoding="utf-8", errors="replace") if output_path.exists() else ""
    events = []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        events.append(event)
    tools = [event["item"]["type"] for event in events
             if isinstance(event.get("item"), dict) and event["item"].get("type") in TOOL_TYPES]
    reroutes = [event.get("to_model") or event.get("toModel") for event in events
                if event.get("type") == "model.rerouted"]
    threads = [event.get("thread_id") for event in events if event.get("type") == "thread.started"]
    usage = [event.get("usage") for event in events if event.get("type") == "turn.completed"]
    response = None
    problems = []
    if code != 0:
        problems.append("CLI returned " + str(code))
    if tools:
        problems.append("Observed tool events: " + ",".join(tools))
    if any(target and target != MODEL for target in reroutes):
        problems.append("Model reroute recorded")
    if not raw:
        problems.append("No final response file")
    else:
        try:
            response = json.loads(raw)
        except ValueError:
            problems.append("Final response is not JSON")
    if response is not None:
        problems.extend(n3.base.check_judge(response, row["model_input"], row["schema"]))
    return {"status": "error" if code != 0 else "invalid" if problems else "valid",
            "response": response, "raw_response": raw, "validation_errors": problems,
            "cli_stdout": stdout, "cli_stderr": stderr, "returncode": code,
            "observed_tool_events": tools, "reported_reroutes": reroutes,
            "event_count": len(events), "thread_ids": threads, "usage_events": usage}


def run(bundle: dict, effort: str, limit: int, timeout: int,
        retry_error: str | None = None) -> None:
    if os.environ.get("ARR_N3_CODEX_RUN") != "YES":
        raise RuntimeError("Set ARR_N3_CODEX_RUN=YES only when ready for Codex calls")
    executable = shutil.which("codex")
    if not executable:
        raise RuntimeError("Codex CLI unavailable")
    login = subprocess.run([executable, "login", "status"], capture_output=True,
                           text=True, timeout=20)
    if login.returncode != 0 or "Logged in" not in (login.stdout + login.stderr):
        raise RuntimeError("Codex login is not ready")
    version = subprocess.check_output([executable, "--version"], text=True, timeout=20).strip()
    RESULTS.mkdir(exist_ok=True)
    lock = RESULTS / "RUNNING.lock"
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.close(descriptor)
    try:
        identity = {"model": MODEL, "cli_version": version,
                    "prepared_inputs_sha256": sha(FROZEN.read_bytes()),
                    "timeout_seconds": timeout, "attempts_per_slot": 1}
        identity_path = RESULTS / "run_identity.json"
        if identity_path.exists() and read(identity_path) != identity:
            raise RuntimeError("Run identity changed; use the same CLI/configuration or a new folder")
        if not identity_path.exists():
            identity_path.write_text(json.dumps(identity, indent=2), encoding="utf-8")
        inflight = RESULTS / "inflight.json"
        if inflight.exists():
            raise RuntimeError("Unresolved interrupted call; inspect inflight.json before resuming")
        existing = terminal_paths()
        if retry_error:
            original = existing.get(retry_error)
            if original is None or read(original)["status"] != "error":
                raise RuntimeError("Retry requires an existing CLI-error slot")
            if "429 Too Many Requests" not in read(original)["cli_stdout"]:
                raise RuntimeError("Only the recorded 429 transport error can be retried")
            pending = [(e, r, rep) for e, r, rep in slots(bundle, effort)
                       if slot_id(e, r, rep) == retry_error]
            if len(pending) != 1:
                raise RuntimeError("Retry slot is not in this effort's frozen inputs")
        else:
            pending = [(e, r, rep) for e, r, rep in slots(bundle, effort)
                       if slot_id(e, r, rep) not in existing]
        if limit and not retry_error:
            pending = pending[:limit]
        print(f"CODEX_N3_PENDING={len(pending)} effort={effort}", flush=True)
        output_dir = RESULTS / ("retries" if retry_error else "slots")
        output_dir.mkdir(exist_ok=True)
        for index, (e, row, rep) in enumerate(pending, 1):
            sid = slot_id(e, row, rep)
            inflight.write_text(json.dumps({"slot_id": sid,
                "started_utc": dt.datetime.now(dt.timezone.utc).isoformat()}), encoding="utf-8")
            print(f"CALL_START {index}/{len(pending)} {sid}", flush=True)
            result = call(executable, e, row, timeout)
            result.update(slot_id=sid, model=MODEL, effort=e, family=row["family"],
                          role=row["role"], arm=row["arm"], repetition=rep,
                          prompt_sha256=row["prompt_sha256"],
                          strict_schema_sha256=row["strict_schema_sha256"],
                          cli_version=version, provider="codex_cli", temperature=None, seed=None)
            destination = output_dir / (f"{sid}__attempt02.json" if retry_error else f"{sid}.json")
            if destination.exists():
                raise RuntimeError("Refusing to overwrite: " + sid)
            destination.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            inflight.unlink()
            print(f"CALL_END {sid} status={result['status']}", flush=True)
            if result["status"] == "error" or result["reported_reroutes"]:
                raise RuntimeError("CLI error/reroute saved; stopped before remaining slots")
    finally:
        lock.unlink(missing_ok=True)
        status(bundle)


def main() -> None:
    global RESULTS
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--prepare", action="store_true")
    choice.add_argument("--validate", action="store_true")
    choice.add_argument("--status", action="store_true")
    choice.add_argument("--run", action="store_true")
    choice.add_argument("--retry-429", metavar="SLOT_ID")
    parser.add_argument("--effort", choices=("medium", "high", "both"), default="both")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--parallel-high", action="store_true",
                        help="Store high-effort calls separately while medium runs")
    args = parser.parse_args()
    if args.limit < 0 or args.timeout < 1:
        parser.error("limit must be nonnegative and timeout positive")
    if args.parallel_high:
        if args.effort != "high":
            parser.error("--parallel-high requires --effort high")
        RESULTS = ROOT / "results_codex_high"
    if args.prepare:
        data = prepared()
        if FROZEN.exists():
            if read(FROZEN) != data:
                raise RuntimeError("Frozen inputs already exist and differ; refusing overwrite")
        else:
            FROZEN.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("CODEX_N3_PREPARED=PASS model_calls=0")
    else:
        data = validate()
        if args.status:
            status(data)
        elif args.run:
            run(data, args.effort, args.limit, args.timeout)
        elif args.retry_429:
            run(data, args.effort, 0, args.timeout, retry_error=args.retry_429)


if __name__ == "__main__":
    main()
