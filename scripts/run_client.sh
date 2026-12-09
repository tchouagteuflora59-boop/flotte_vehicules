#!/bin/sh
# Usage : scripts/run_client.sh 1   -> appareil "client1" sur le port 9001
N="${1:-1}"
cd "$(dirname "$0")/.." && python main.py --device "client$N" --port "$((9000 + N))" --sim-network on
