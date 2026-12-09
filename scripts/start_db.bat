@echo off
rem Demarre PostgreSQL dans Docker (db\init.sql s'execute au premier demarrage, volume vide).
rem Pour repartir de zero : docker compose down -v
cd /d "%~dp0.."
rem .env est facultatif (tout a une valeur par defaut) ; copie seulement si un modele .env.example existe
if not exist .env if exist .env.example (
    copy .env.example .env >nul
    echo .env cree a partir de .env.example
)
if exist .env findstr /r /c:"^DATABASE_URL=.*:5432/" .env >nul 2>&1 && (
    echo ATTENTION : DATABASE_URL de .env utilise encore le port 5432. Supprimez cette ligne ^(le port vient de DB_PORT^)
    echo ou remplacez 5432 par la valeur de DB_PORT ^(5433 par defaut^).
)
docker compose up -d
