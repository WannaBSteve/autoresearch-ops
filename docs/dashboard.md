# Nirvana research view

The page has four focused views: **结果** (current loss, historical checkpoint
scores, and the next decision), **数据** (counts, task families, and a training
sample), **方法** (the six-step iteration), and **轨迹** (six representative
ALFWorld rollouts). Counts of failures and correction pages are not a coverage
percentage: one failure can yield multiple correction points. Every call node
opens its recorded public input, action,
environment feedback, and token use when available. The original source
rollouts, group ledger, action dataset, train log, and evaluation summaries
remain on the research host; only bounded summaries and previews are copied.

The viewer is an **observation layer**, not another experiment scheduler. It
does not launch jobs, mutate research artifacts, upload model weights, or claim
that an Agent's conversation status proves an experiment is healthy. Its web
server only reads small JSON records. Code lives in this repository; state
lives in a separate directory and can be moved or backed up independently.

## Start locally

Python 3.9+ and no third-party packages are required:

```sh
STATE_DIR=/absolute/path/outside/this/repository/autoresearch-ops-state
python3 dashboard/ops.py --state-dir "$STATE_DIR" serve
```

Open `http://127.0.0.1:8765/`. The server binds to loopback by default and
has no write endpoint. It refreshes the browser every 15 seconds. A running
status or resource sample older than two minutes is shown as stale rather
than silently continuing to say “running.”

On macOS, use `dashboard/start-mac.sh /absolute/state/directory` to start
Docker Desktop if needed, build and run the container, open the page, and keep
the host-side Nirvana collector active in that terminal. The one-time local
launcher can use Docker Desktop's bundled CLI even if `docker` is not on PATH.

To run only the web viewer in Docker manually:

```sh
export OPS_STATE_DIR=/absolute/path/outside/this/repository/autoresearch-ops-state
mkdir -p "$OPS_STATE_DIR"
docker compose -f dashboard/compose.yaml up --build -d
```

The state directory is mounted **read-only** in the container; only
`127.0.0.1:8765` is published. Run collectors on the host and use this same
state directory. In a second host terminal, use `python3 dashboard/ops.py
--state-dir "$STATE_DIR" watch-nirvana` to keep the Nirvana collector live.
The container never receives SSH credentials.
The base image is pinned to an official Astral Python 3.12 image on GHCR;
this avoids relying on Docker Hub in networks where Docker Hub times out.

## Data contract, version 1

Each record is an atomic, small JSON file under a separate `STATE_DIR`:

```text
STATE_DIR/
  runs/<id>.json       # one planned or actual combination
  agents/<id>.json     # human/Agent task heartbeat and decision request
  resources/<id>.json  # sampled accelerator or host metrics
  sources/<id>.json    # collector connection health
  studies/<id>.json    # research summary, metrics and evidence index
  traces/<id>.json     # bounded call-by-call evidence preview
```

A run requires `id`, `model`, `preset`, `benchmark`, `status`; useful optional
fields include `project`, `rq`, `stage`, `host`, `observed_at`, `reason`,
`config_path`, `log_path`, `result_path`, a bounded `config_preview` and a
bounded `log_tail`. Status is
one of `planned`, `running`, `succeeded`, `failed`, `cancelled`, `unknown`.
`observed_at` is ISO 8601 UTC. A failed connection is recorded in `sources`
and does **not** turn the last known running run into a claimed failure.
Resource records retain at most 60 small samples so the UI can show a
10-minute mean next to the instantaneous accelerator utilization; occupied
device memory by itself does not prove active compute.

The paths are references, not copies. The web server does not offer arbitrary
filesystem reads: the collector includes at most 16 KiB of log tail in a run,
and each research/trace JSON record has a 256 KiB ceiling. Full logs, configs,
checkpoints and results stay in their original location. RQ tables remain the
source of truth for research results; the view is a live, inspectable summary.

To create a 2 × 3 × 5 plan, save a small spec outside the repo:

```json
{
  "project": "my-study",
  "rq": "RQ-001",
  "models": ["model-a", "model-b"],
  "presets": ["small", "medium", "large"],
  "benchmarks": ["bench-1", "bench-2", "bench-3", "bench-4", "bench-5"]
}
```

Then run `python3 dashboard/ops.py --state-dir "$STATE_DIR" plan-matrix
--spec /absolute/path/to/matrix.json`. Existing records are never overwritten
by `plan-matrix`. Update a run at a meaningful milestone:

```sh
python3 dashboard/ops.py --state-dir "$STATE_DIR" record-run \
  --id my-run --project my-study --rq RQ-001 \
  --model model-a --preset small --benchmark bench-1 \
  --status running --stage training --host worker-1 \
  --config-path /runs/my-run/config.yaml \
  --log-path /runs/my-run/train.log \
  --result-path /runs/my-run/result.json \
  --log-tail-file /runs/my-run/train.log \
  --config-preview-file /runs/my-run/config.yaml
```

Only the last 16 KiB of `--log-tail-file` and first 8 KiB of
`--config-preview-file` are copied into state. Do not put credentials or
sensitive text in either file. Agent records are deliberately
separate from runs:

```sh
python3 dashboard/ops.py --state-dir "$STATE_DIR" record-agent \
  --id lead --name "Lead Agent" --project my-study --status blocked \
  --task "choose next experiment" \
  --decision "Choose between RQ-002 and RQ-003" \
  --task-id a-codex-task-id
```

This is an explicit heartbeat, not a hidden scrape of the Codex app. Other
agents may write the same protocol from Python, shell, Claude, Gemini, or
their own runner. The source app's task ID is a reference; this viewer does
not impersonate or control that Agent.

## Nirvana: observe an existing SSH-run experiment

`observe-nirvana` is a read-only adapter for the existing ALFWorld runner. It
connects through an already-configured SSH alias, reads `<prefix>.stage`,
`<prefix>.pid`, the stage log, group count, `ppu-smi`, the frontier and dataset
summaries, historical training/evaluation metrics, and a bounded sample of
accepted causal corrections. It writes small JSON to the local state directory.
It does not start, kill, resume, or edit
any process on the remote host. Do not pass a raw IP/port or expose a service:

```sh
python3 dashboard/ops.py --state-dir "$STATE_DIR" observe-nirvana \
  --ssh-alias MY_EXISTING_SSH_ALIAS \
  --repo /absolute/remote/research/repository \
  --run-dir artifacts/runs/CURRENT_RUN_DIRECTORY \
  --prefix CURRENT_RUN_PREFIX \
  --task-id OPTIONAL_CODEX_TASK_ID
```

Use `--prefix latest` for an actively iterated runner that creates a new
prefix for each attempt. It selects the most recently modified top-level
`.stage` file; each attempt gets its own run record. If a fixed prefix's
stage file disappears, the previous run record is preserved and the source
is marked unhealthy instead of rewriting history as a new failure.

The remote Python executable defaults to the current Nirvana venv path; use
`--remote-python /absolute/remote/python` if the server changes. To keep the
sample live, place a host-local `nirvana-observer.json` in `STATE_DIR`:

```json
{
  "ssh_alias": "MY_EXISTING_SSH_ALIAS",
  "repo": "/absolute/remote/research/repository",
  "run_dir": "artifacts/runs/CURRENT_RUN_DIRECTORY",
  "prefix": "latest",
  "task_id": "OPTIONAL_CODEX_TASK_ID"
}
```

Then start `python3 dashboard/ops.py --state-dir "$STATE_DIR" serve
--watch-nirvana`. Alternatively, set `OPS_NIRVANA_SSH`, `OPS_NIRVANA_REPO`,
`OPS_NIRVANA_RUN_DIR`, and `OPS_NIRVANA_PREFIX`; environment variables override
the local config. The collector polls every 30 seconds by default and
marks the connection unhealthy on SSH errors. A running job with a missing
process is shown as **unknown**, not automatically failed.

When the web viewer runs in Docker, run `watch-nirvana` instead of
`serve --watch-nirvana` on the host. This command only updates small JSON
records and opens no HTTP port.

The current research page is intentionally Nirvana-specific; the state protocol
and observer/viewer separation can be reused for another project. Rollout
artifacts record step-level public observations/actions, not complete serialized
API prompts. The view reconstructs each step's public input from the previous
environment response and explicitly marks the teacher's original prompt as
unavailable. Do not interpret it as a verbatim API transcript. A new host only
needs a collector that emits the same records. Never mount SSH credentials
inside the dashboard container or publish the dashboard on a public address.

## Verification

`python3 -m unittest discover -s tests -v` checks state safety, a 30-cell
matrix, remote probe handling, and connection-error behavior. Browser and
Docker runtime checks should be repeated on the deployment host.
