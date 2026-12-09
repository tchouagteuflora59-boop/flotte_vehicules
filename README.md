# flot_v : gestion de flotte de véhicules (PySide6 + PostgreSQL)

Application de bureau hors ligne, utilisable sur le réseau local d'une entreprise.
Deux types de comptes : **Super Administrateur** (poste central : serveur, base de données, valide les comptes)
et **Administrateur** (autres postes : véhicules, maintenances et trajets en lecture, ajout, modification, suppression).
La section chauffeurs n'est pas encore construite.

## Démarrage (simulation sur une seule machine)
```
python -m venv .venv && . .venv/bin/activate     # Windows : .venv\Scripts\activate
pip install -r requirements.txt
scripts/start_db.sh                               # Windows : scripts\start_db.bat
scripts/run_superuser.sh                          # 1. crée le Super Administrateur, démarre le serveur 127.0.0.1:8765
scripts/run_client.sh 1                           # 2. appareil client1 sur le port 9001
scripts/run_client.sh 2                           # 3. appareil client2 sur le port 9002
```
Le fichier `.env` est facultatif : sans lui, les valeurs par défaut s'appliquent (`DB_PORT=5433`, base `flotv`, etc.).
`start_db` lance PostgreSQL dans Docker.
Sous Windows, utilisez les fichiers `.bat` du dossier `scripts`.

### Base de données
- Le port publié par Docker est **`DB_PORT` (5433 par défaut)**, et non 5432 : ce dernier est souvent déjà pris par un
  PostgreSQL installé sur Windows ou réservé par Hyper-V (erreur « forbidden by access permissions »).
  La même variable `DB_PORT` du fichier `.env` est lue par Docker **et** par l'application : ils ne peuvent pas diverger.
- `db/init.sql` crée les tables et insère des données d'exemple (une dizaine de véhicules, des maintenances, des trajets).
  PostgreSQL ne l'exécute qu'à la **création du volume**. Aucun compte n'y figure : le Super Administrateur est créé au
  premier lancement de l'application.
- Si le message « password authentication failed » apparaît, c'est qu'un autre PostgreSQL répond sur le port visé :
  vérifiez `netstat -ano | findstr :5433`.

### Remettre la démonstration à zéro
```
docker compose down -v          # efface la base (et rejoue db/init.sql au prochain démarrage)
rm -rf ~/.flot_v                # Windows : supprimer le dossier %USERPROFILE%\.flot_v
```
Les deux sont nécessaires : sinon l'appareil se croit encore Super Administrateur alors que la base est vide.

### Photos des véhicules
Chaque véhicule a une photo (colonne `vehicles.image_url`, obligatoire). Trois formes de référence :
`https://...` (image en ligne), `wikipedia:<Article>` (photo principale de l'article Wikipédia) ou `upload:<jeton>`
(photo envoyée depuis un poste avec « Choisir une photo », stockée dans la colonne `image_data`).
- Seul le **serveur** télécharge les photos en ligne, une seule fois, puis les garde en cache (`~/.flot_v/media`).
  Les autres postes les reçoivent par l'API : ils n'ont jamais besoin d'Internet.
- Sans Internet ou si une photo est introuvable, une illustration du type de véhicule s'affiche : aucun véhicule sans image.
- Un véhicule créé sans photo reçoit la photo par défaut de son type (`DEFAULT_IMAGE` dans `flotv/server/media.py`).
- Les photos des données d'exemple viennent de Wikimedia Commons et Wikipédia (licences libres, attribution sur les pages
  de ces images). Pour la présentation finale, remplacez-les par vos propres photos depuis l'application.
- Une base créée avant les photos est mise à niveau **automatiquement** au démarrage du serveur (colonnes ajoutées,
  photo par défaut selon le type pour les véhicules existants). Rien à faire, rien n'est perdu.

### Couleurs de l'application
Toutes les couleurs viennent de **deux valeurs** au début de `flotv/ui/theme.py` : `PRIMARY` et `PRIMARY_DARK`
(ou `FLOTV_PRIMARY=#0E9F6E` et `FLOTV_PRIMARY_DARK=#047857` dans un fichier `.env`, sans toucher au code). Les fonds, bordures, textes, pastilles,
ombres, icônes, graphiques et illustrations de véhicules en sont déduits. Les couleurs d'état (vert, orange, rouge)
restent indépendantes pour garder leur sens.

## Comment la simulation fonctionne
- Le serveur écoute sur **une seule adresse** (`127.0.0.1:8765`) et reste le seul programme qui parle à PostgreSQL.
- Chaque appareil simulé est une instance séparée avec **son propre port** (9001, 9002...) : ce port joue le rôle de
  l'adresse IP d'un vrai poste. L'appareil s'enregistre auprès du serveur et écoute ce port pour recevoir ses notifications.
- Chaque appareil a son dossier de réglages `~/.flot_v/<nom>/`.
- Premier lancement : sans réseau (simulé par `--sim-network off`), l'appareil devient le Super Administrateur ; avec réseau,
  il demande l'autorisation puis l'adresse IP et le port du Super Administrateur.
- Un compte Administrateur reste « en attente » tant que le Super Administrateur ne l'a pas validé (page Validation des comptes).
- Le compte du Super Administrateur ne peut pas être refusé (le système serait verrouillé).

## Règles de gestion
- Un seul Super Administrateur par base (vérifié côté serveur).
- L'immatriculation est unique, sans tenir compte des majuscules (`lt 101 aa` = `LT 101 AA`).
- Terminer une maintenance remet un véhicule « en maintenance » en service.
- Un véhicule qui a des maintenances ou des trajets ne peut pas être supprimé : supprimez d'abord son historique.

## Passer sur un vrai réseau
Lancez le serveur avec `--bind 0.0.0.0` sur le poste Super Administrateur, puis saisissez son adresse `192.168.x.x` sur les autres postes.
Prévoir une IP fixe pour ce poste et ouvrir le port 8765 dans son pare-feu. Le trafic n'est pas chiffré (HTTP).

## Tests
```
pytest                                    # API sur une base SQLite temporaire, sans Docker
FLOTV_TEST_DATABASE_URL=postgresql+psycopg://flotv:flotv_dev@127.0.0.1:5433/flotv_test pytest   # sur PostgreSQL
```
La variable `FLOTV_TEST_DATABASE_URL` doit désigner une base **jetable** : ses tables sont supprimées à chaque test.
