#!/bin/zsh
set -eu

script_dir=$(cd "$(dirname "$0")" && pwd)
repo_dir=$(cd "$script_dir/.." && pwd)
state_dir=${1:?Pass the absolute research-ops state directory as the first argument}

if [[ "$state_dir" != /* ]]; then
  print -u2 "The state directory must be an absolute path."
  exit 2
fi
mkdir -p "$state_dir"

# Docker Desktop's CLI may be installed without its credential helper on PATH.
# Keep the adjustment local to this launcher, not the user's shell profile.
if [[ -d /Applications/Docker.app/Contents/Resources/bin ]]; then
  export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
fi

if command -v docker >/dev/null 2>&1; then
  docker_bin=$(command -v docker)
elif [[ -x /Applications/Docker.app/Contents/Resources/bin/docker ]]; then
  docker_bin=/Applications/Docker.app/Contents/Resources/bin/docker
else
  print -u2 "Docker CLI not found. Install Docker Desktop first."
  exit 1
fi

open -a /Applications/Docker.app
ready=0
for attempt in {1..60}; do
  if "$docker_bin" info >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 1
done
if [[ "$ready" != 1 ]]; then
  print -u2 "Docker engine did not become ready. Check Docker Desktop for a setup prompt."
  exit 1
fi

OPS_STATE_DIR="$state_dir" "$docker_bin" compose -f "$script_dir/compose.yaml" up --build -d --wait --wait-timeout 60
print "Research Ops: http://127.0.0.1:8765/"
print "Leave this terminal open for the host-side Nirvana collector; Control-C stops only the collector."
open http://127.0.0.1:8765/
exec python3 "$repo_dir/dashboard/ops.py" --state-dir "$state_dir" watch-nirvana
