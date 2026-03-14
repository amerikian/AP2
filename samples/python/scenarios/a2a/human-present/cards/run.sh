#!/bin/bash

# A script to automate the execution of the card_payment example.
# It starts all necessary servers and agents in the background,
# and then runs the client.

# Exit immediately if any command exits with a non-zero status.
set -e

# Default payment method
PAYMENT_METHOD="CARD"
SHOPPING_AGENT_PORT="${SHOPPING_AGENT_PORT:-8000}"

# Parse command-line arguments
while [[ "$#" -gt 0 ]]; do
    case $1 in
        --payment-method) PAYMENT_METHOD="${2:?--payment-method requires an argument}"; shift ;;
    --shopping-agent-port) SHOPPING_AGENT_PORT="${2:?--shopping-agent-port requires an argument}"; shift ;;
        *) echo "Unknown parameter passed: $1"; exit 1 ;;
    esac
    shift
done

export PAYMENT_METHOD

if ! [[ "$SHOPPING_AGENT_PORT" =~ ^[0-9]+$ ]]; then
  echo "Error: SHOPPING_AGENT_PORT must be a numeric value."
  exit 1
fi

if [ "$SHOPPING_AGENT_PORT" -ge 8001 ] && [ "$SHOPPING_AGENT_PORT" -le 8003 ]; then
  echo "Error: SHOPPING_AGENT_PORT ($SHOPPING_AGENT_PORT) conflicts with reserved backend ports 8001-8003."
  echo "Please use 8000 or any other open port outside 8001-8003."
  exit 1
fi

is_port_in_use() {
  local port="$1"
  lsof -iTCP:"$port" -sTCP:LISTEN -nP -t >/dev/null 2>&1
}

port_owner_pid() {
  local port="$1"
  lsof -iTCP:"$port" -sTCP:LISTEN -nP -t | head -n 1
}

wait_for_port_release() {
  local port="$1"
  for _ in {1..10}; do
    if ! is_port_in_use "$port"; then
      return 0
    fi
    sleep 0.2
  done
  return 1
}

ensure_port_available() {
  local port="$1"
  local label="$2"
  local expected_pattern="$3"

  if ! is_port_in_use "$port"; then
    return 0
  fi

  local pid
  pid=$(port_owner_pid "$port")
  local cmd
  cmd=$(ps -p "$pid" -o args= 2>/dev/null || true)

  if [ -n "$expected_pattern" ] && [[ "$cmd" == *"$expected_pattern"* ]]; then
    echo "Port $port ($label) is held by a stale demo process (pid:$pid). Stopping it..."
    kill "$pid" 2>/dev/null || true
    if wait_for_port_release "$port"; then
      return 0
    fi

    echo "Error: Failed to release port $port for $label."
    exit 1
  fi

  if [ "$label" = "Shopping Agent" ]; then
    local candidate_port="$port"
    for _ in {1..20}; do
      candidate_port=$((candidate_port + 1))
      if [ "$candidate_port" -ge 8001 ] && [ "$candidate_port" -le 8003 ]; then
        continue
      fi
      if ! is_port_in_use "$candidate_port"; then
        SHOPPING_AGENT_PORT="$candidate_port"
        echo "Port $port is already in use by a non-demo process. Switching Shopping Agent to port $SHOPPING_AGENT_PORT."
        return 0
      fi
    done
    echo "Error: Could not find an open port for the Shopping Agent after checking 20 ports."
    exit 1
  fi

  echo "Error: Port $port required for $label is already in use by:"
  echo "  $cmd"
  echo "Please stop that process before retrying."
  exit 1
}

# The directory containing the agents.
AGENTS_DIR="samples/python/src/roles"
# A directory to store logs.
LOG_DIR=".logs"

if [ ! -d "$AGENTS_DIR" ]; then
  echo "Error: Directory '$AGENTS_DIR' not found."
  echo "Please run this script from the root of the repository."
  exit 1
fi

if [ -f .env ]; then
  set -a
  source .env
  set +a
fi

USE_VERTEXAI=$(printf "%s" "${GOOGLE_GENAI_USE_VERTEXAI}" | tr '[:upper:]' '[:lower:]')
if [ -z "${GOOGLE_API_KEY}" ] && [ "${USE_VERTEXAI}" != "true" ]; then
  echo "Please set your GOOGLE_API_KEY environment variable before running."
  echo "Alternatively, set GOOGLE_GENAI_USE_VERTEXAI=true to use Vertex AI with ADC."
  exit 1
fi

# Set up and activate a virtual environment.
echo "Setting up the Python virtual environment..."

if [ ! -d ".venv" ]; then
  uv venv
fi

# Detect the correct activation script path based on the operating system
case "$OSTYPE" in
  msys* | cygwin*)
    # Windows (Git Bash, MSYS2, or Cygwin)
    source .venv/Scripts/activate
    ;;
  *)
    # Unix/Linux/macOS
    source .venv/bin/activate
    ;;
esac
echo "Virtual environment activated."

echo "Installing project in editable mode..."
uv pip install -e .

# Create a directory for log files.
mkdir -p "$LOG_DIR"

# This function is called automatically when the script exits (for any reason)
# to ensure all background processes are terminated.
cleanup() {
  echo ""
  echo "Shutting down background processes..."
  if [ ${#pids[@]} -ne 0 ]; then
    # Kill all processes using their PIDs stored in the array.
    # The 2>/dev/null suppresses "Terminated" messages or errors if a process is already gone.
    kill "${pids[@]}" 2>/dev/null
    wait "${pids[@]}" 2>/dev/null
  fi
  echo "Cleanup complete."
}

# Trap the EXIT signal to call the cleanup function. This ensures cleanup
# runs whether the script finishes successfully, fails, or is interrupted.
trap cleanup EXIT

# Explicitly sync to ensures the virtual environment is up to date.
echo "Syncing virtual environment with uv sync..."
if uv sync --package ap2-samples; then
  echo "Virtual environment synced successfully."
else
  echo "Error: uv sync failed. Aborting deployment."
  exit 1
fi

# Clear old logs.
echo "Clearing the logs directory..."
if [ -d "$LOG_DIR" ]; then
  rm -f "$LOG_DIR"/*
fi

# Start all the remote agents & servers.
pids=()

ensure_port_available 8001 "Merchant Agent" "roles.merchant_agent"
ensure_port_available 8002 "Credentials Provider" "roles.credentials_provider_agent"
ensure_port_available 8003 "Card Processor Agent" "roles.merchant_payment_processor_agent"
ensure_port_available "$SHOPPING_AGENT_PORT" "Shopping Agent" "$AGENTS_DIR"

echo ""
echo "Starting remote servers and agents as background processes..."

# uv sync is explicitly run before starting any agents.
# Prevent servers starting in parallel from colliding by trying to sync again.
UV_RUN_CMD="uv run --no-sync"

if [ -f ".env" ]; then
  UV_RUN_CMD="$UV_RUN_CMD --env-file .env"
fi

echo "-> Starting the Merchant Agent (port:8001 log:$LOG_DIR/merchant_agent.log)..."
$UV_RUN_CMD --package ap2-samples python -m roles.merchant_agent >"$LOG_DIR/merchant_agent.log" 2>&1 &
pids+=($!)

echo "-> Starting the Credentials Provider (port:8002 log:$LOG_DIR/credentials_provider_agent.log)..."
$UV_RUN_CMD --package ap2-samples python -m roles.credentials_provider_agent >"$LOG_DIR/credentials_provider_agent.log" 2>&1 &
pids+=($!)

echo "-> Starting the Card Processor Agent (port:8003 log:$LOG_DIR/mpp_agent.log)..."
$UV_RUN_CMD --package ap2-samples python -m roles.merchant_payment_processor_agent >"$LOG_DIR/mpp_agent.log" 2>&1 &
pids+=($!)

echo ""
echo "All remote servers are starting."

echo "Starting the Shopping Agent on port $SHOPPING_AGENT_PORT..."
$UV_RUN_CMD --package ap2-samples adk web --host 0.0.0.0 --port "$SHOPPING_AGENT_PORT" $AGENTS_DIR
