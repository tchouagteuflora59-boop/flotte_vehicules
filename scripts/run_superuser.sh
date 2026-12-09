#!/bin/sh
# Poste Super Administrateur : simule "aucun réseau", héberge le serveur sur 127.0.0.1:8765
cd "$(dirname "$0")/.." && python main.py --device superuser --sim-network off
