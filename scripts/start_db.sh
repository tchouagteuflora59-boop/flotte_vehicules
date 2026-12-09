#!/bin/sh
# Démarre PostgreSQL dans Docker. Au tout premier démarrage (volume vide), db/init.sql crée les tables
# et les données d'exemple. Pour repartir de zéro : docker compose down -v
cd "$(dirname "$0")/.." || exit 1
# .env est facultatif (tout a une valeur par défaut) ; on le crée seulement si un modèle .env.example existe
if [ ! -f .env ] && [ -f .env.example ]; then
    cp .env.example .env && echo ".env créé à partir de .env.example"
fi
if [ -f .env ] && grep -qE '^DATABASE_URL=.*:5432/' .env; then
    echo "ATTENTION : DATABASE_URL de .env utilise encore le port 5432. Supprimez cette ligne (le port vient de DB_PORT)" >&2
    echo "ou remplacez 5432 par la valeur de DB_PORT (5433 par défaut)." >&2
fi
docker compose up -d
