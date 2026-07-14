#!/usr/bin/env bash
# Launch an OpenGhost py5 sketch on macOS.
#
# Usage:
#   ./run_mac.sh lorenz_attractor.py
#   ./run_mac.sh boids.py
#
# This sets JAVA_HOME to the Homebrew OpenJDK 17 and runs the sketch
# inside the project's .venv.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKETCH="${1:-lorenz_attractor.py}"

export JAVA_HOME="$(/usr/libexec/java_home -v 17 2>/dev/null || echo /opt/homebrew/opt/openjdk@17)"

exec "$HERE/.venv/bin/python" "$HERE/$SKETCH"
