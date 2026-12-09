"""Photos des véhicules : références, photo par défaut selon le type, téléchargement et cache disque.

Seul le serveur (poste Super Administrateur) télécharge les photos en ligne ; les autres postes les reçoivent
par l'API, ils n'ont donc jamais besoin d'Internet. Si une photo est introuvable, l'interface dessine à la place
une illustration du type de véhicule : un véhicule n'est jamais affiché sans image.

Une référence (colonne vehicles.image_url) est :
  - une adresse https://...                         (image en ligne)
  - wikipedia:<Titre_de_l_article>                  (photo principale de l'article Wikipédia, libre de droits)
  - upload:<jeton>                                  (photo envoyée depuis un poste, stockée dans vehicles.image_data)
"""
import hashlib
import os
import re
from pathlib import Path
from urllib.parse import quote

import httpx

COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/{}?width=500"
# Photo attribuée à un véhicule créé sans photo, selon son type.
DEFAULT_IMAGE = {
    "camion": COMMONS.format("Actros182201.jpg"),
    "pickup": COMMONS.format("2016_Toyota_HiLux_Invincible_D-4D_4WD_2.4_Front.jpg"),
    "jeep": "wikipedia:Toyota_Land_Cruiser_(J70)",
    "fourgon": "wikipedia:Renault_Master",
    "berline": "wikipedia:Toyota_Corolla",
}
MAX_BYTES = 8 * 1024 * 1024
UPLOAD_PREFIX = "upload:"
USER_AGENT = "flot_v/1.0 (application locale de gestion de flotte; https://github.com/aaneeeek/flotte_vehicules) httpx"


class MediaError(Exception):
    pass


def cache_dir() -> Path:
    d = Path(os.getenv("FLOTV_MEDIA_DIR") or Path.home() / ".flot_v" / "media")
    d.mkdir(parents=True, exist_ok=True)
    return d


def sniff(data: bytes) -> str | None:
    """Type MIME d'après les premiers octets (on ne se fie ni à l'extension ni à l'en-tête HTTP)."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def http_get(url: str, accept: str = "image/*") -> bytes:
    """Téléchargement HTTP (isolé dans une fonction pour pouvoir le remplacer dans les tests)."""
    try:
        r = httpx.get(url, headers={"User-Agent": USER_AGENT, "Accept": accept}, timeout=15, follow_redirects=True)
        r.raise_for_status()
    except httpx.HTTPError as e:
        raise MediaError(f"Téléchargement impossible : {url}") from e
    if len(r.content) > MAX_BYTES:
        raise MediaError("Image trop volumineuse")
    return r.content


def _wikipedia_image_url(title: str) -> str:
    """Adresse de la photo principale d'un article Wikipédia (API REST officielle), en largeur 500 px."""
    import json
    data = json.loads(http_get("https://en.wikipedia.org/api/rest_v1/page/summary/" + quote(title, safe="()_,"), "application/json"))
    thumb = (data.get("thumbnail") or {}).get("source")
    if not thumb:
        raise MediaError(f"Pas de photo pour l'article « {title} »")
    return re.sub(r"/\d+px-", "/500px-", thumb)  # largeurs autorisées par Wikimedia : 250, 330, 500, 960...


def fetch_remote(ref: str) -> bytes:
    url = _wikipedia_image_url(ref.removeprefix("wikipedia:")) if ref.startswith("wikipedia:") else ref
    if not url.startswith(("https://", "http://")):
        raise MediaError("Référence d'image inconnue")
    return http_get(url)


def load(ref: str) -> tuple[bytes, str]:
    """Octets et type MIME d'une photo en ligne, téléchargée une seule fois puis servie depuis le cache disque."""
    f = cache_dir() / (hashlib.sha256(ref.encode()).hexdigest()[:40] + ".img")
    if f.exists():
        data = f.read_bytes()
    else:
        data = fetch_remote(ref)
        if not sniff(data):
            raise MediaError("Le fichier téléchargé n'est pas une image JPEG, PNG, WebP ou GIF")
        f.write_bytes(data)
    return data, sniff(data) or "application/octet-stream"
