import json

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from flotv.db.migrate import upgrade
from flotv.db.models import Vehicle
from flotv.db.session import SessionLocal
from flotv.server import media

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
VEHICLE = {"plate": "LT 101 AA", "model": "Toyota Hilux", "vtype": "pickup", "year": 2022, "mileage": 1000}


@pytest.fixture(autouse=True)
def media_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("FLOTV_MEDIA_DIR", str(tmp_path))
    return tmp_path


def new_vehicle(client, h, **kw):
    r = client.post("/vehicles", json=VEHICLE | kw, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


# --- chaque véhicule a une photo ---------------------------------------------------------

@pytest.mark.parametrize("vtype", sorted(media.DEFAULT_IMAGE))
def test_every_new_vehicle_gets_the_default_photo_of_its_type(client, sa, vtype):
    v = new_vehicle(client, sa, vtype=vtype)
    assert v["image_url"] == media.DEFAULT_IMAGE[vtype]
    assert "image_data" not in v and v["next_maintenance"] is None


def test_default_photo_follows_a_type_change_but_a_custom_photo_does_not(client, sa):
    v = new_vehicle(client, sa)
    r = client.put(f"/vehicles/{v['id']}", json=VEHICLE | {"vtype": "berline"}, headers=sa)
    assert r.json()["image_url"] == media.DEFAULT_IMAGE["berline"]
    client.put(f"/vehicles/{v['id']}/image", content=JPEG, headers=sa)
    r = client.put(f"/vehicles/{v['id']}", json=VEHICLE | {"vtype": "camion"}, headers=sa)
    assert r.json()["image_url"].startswith("upload:")


def test_database_refuses_a_vehicle_without_photo(client, sa):
    with SessionLocal() as s, pytest.raises(IntegrityError):
        s.add(Vehicle(plate="X", model="X", vtype="jeep", year=2020))  # image_url manquant
        s.commit()
    with SessionLocal() as s, pytest.raises(IntegrityError):
        s.add(Vehicle(plate="Y", model="Y", vtype="jeep", year=2020, image_url="upload:abc"))  # « upload » sans octets
        s.commit()


def test_vehicle_list_gives_next_maintenance(client, sa):
    v = new_vehicle(client, sa)
    for d, st in (("2026-12-20", "PLANIFIEE"), ("2026-12-05", "PLANIFIEE"), ("2026-11-01", "TERMINEE")):
        client.post("/maintenance", json={"vehicle_id": v["id"], "kind": "x", "planned_date": d, "status": st}, headers=sa)
    assert client.get("/vehicles", headers=sa).json()[0]["next_maintenance"] == "2026-12-05"


# --- photo envoyée depuis un poste -------------------------------------------------------

def test_upload_download_and_reset(client, sa):
    v = new_vehicle(client, sa)
    r = client.put(f"/vehicles/{v['id']}/image", content=PNG, headers=sa)
    assert r.status_code == 200 and r.json()["image_url"].startswith("upload:")
    first = r.json()["image_url"]
    got = client.get(f"/vehicles/{v['id']}/image", headers=sa)
    assert got.status_code == 200 and got.content == PNG and got.headers["content-type"] == "image/png"
    assert "image_data" not in client.get("/vehicles", headers=sa).json()[0]
    # une nouvelle photo change le jeton, ce qui force les postes à la recharger
    assert client.put(f"/vehicles/{v['id']}/image", content=JPEG, headers=sa).json()["image_url"] != first
    r = client.delete(f"/vehicles/{v['id']}/image", headers=sa)
    assert r.json()["image_url"] == media.DEFAULT_IMAGE["pickup"]


def test_upload_rejects_non_images_and_oversized_files(client, sa, monkeypatch):
    v = new_vehicle(client, sa)
    assert client.put(f"/vehicles/{v['id']}/image", content=b"<svg onload=alert(1)>", headers=sa).status_code == 415
    assert client.put(f"/vehicles/{v['id']}/image", content=b"%PDF-1.4", headers=sa).status_code == 415
    assert client.put("/vehicles/999/image", content=JPEG, headers=sa).status_code == 404
    monkeypatch.setattr(media, "MAX_BYTES", 10)
    assert client.put(f"/vehicles/{v['id']}/image", content=JPEG, headers=sa).status_code == 413


def test_image_routes_need_a_token(client, sa):
    v = new_vehicle(client, sa)
    assert client.get(f"/vehicles/{v['id']}/image").status_code == 401
    assert client.put(f"/vehicles/{v['id']}/image", content=JPEG).status_code == 401


# --- photo en ligne : téléchargée une fois, puis servie depuis le cache -------------------

def fake_web(monkeypatch, calls):
    def http_get(url, accept="image/*"):
        calls.append(url)
        if "api/rest_v1/page/summary/Toyota_Corolla" in url:
            return json.dumps({"thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/C.jpg/330px-C.jpg"}}).encode()
        if url.startswith("https://upload.wikimedia.org/") or url.startswith("https://commons.wikimedia.org/"):
            return JPEG
        raise media.MediaError("introuvable")
    monkeypatch.setattr(media, "http_get", http_get)


def test_wikipedia_photo_is_resolved_downloaded_and_cached(client, sa, monkeypatch):
    calls = []
    fake_web(monkeypatch, calls)
    v = new_vehicle(client, sa, vtype="berline")  # photo par défaut : wikipedia:Toyota_Corolla
    r = client.get(f"/vehicles/{v['id']}/image", headers=sa)
    assert r.status_code == 200 and r.content == JPEG
    assert calls[-1] == "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/C.jpg/500px-C.jpg"
    n = len(calls)
    assert client.get(f"/vehicles/{v['id']}/image", headers=sa).content == JPEG
    assert len(calls) == n  # servie depuis le cache disque, aucun nouveau téléchargement


def test_direct_url_photo(client, sa, monkeypatch):
    calls = []
    fake_web(monkeypatch, calls)
    v = new_vehicle(client, sa, vtype="pickup")
    assert client.get(f"/vehicles/{v['id']}/image", headers=sa).content == JPEG
    assert calls == [media.DEFAULT_IMAGE["pickup"]]


def test_unreachable_photo_gives_404_so_the_app_draws_an_illustration(client, sa, monkeypatch):
    fake_web(monkeypatch, [])
    v = new_vehicle(client, sa, vtype="fourgon")  # wikipedia:Renault_Master : le faux web ne le connaît pas
    assert client.get(f"/vehicles/{v['id']}/image", headers=sa).status_code == 404


def test_downloaded_file_must_be_an_image(client, sa, monkeypatch):
    monkeypatch.setattr(media, "http_get", lambda url, accept="image/*": b"<html>Erreur</html>")
    v = new_vehicle(client, sa)
    assert client.get(f"/vehicles/{v['id']}/image", headers=sa).status_code == 404


# --- mise à niveau d'une base créée avant les photos -------------------------------------

def test_old_database_is_upgraded(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path}/old.db")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE vehicles (id INTEGER PRIMARY KEY, plate VARCHAR(20), model VARCHAR(80), vtype VARCHAR(20), "
                       "year INTEGER, mileage INTEGER, status VARCHAR(20))"))
        c.execute(text("INSERT INTO vehicles VALUES (1,'A','Hilux','pickup',2020,0,'EN_SERVICE'),(2,'B','Master','fourgon',2020,0,'EN_SERVICE')"))
    upgrade(eng)
    upgrade(eng)  # rejouable sans effet
    with eng.connect() as c:
        rows = dict(c.execute(text("SELECT plate, image_url FROM vehicles")).all())
    assert rows == {"A": media.DEFAULT_IMAGE["pickup"], "B": media.DEFAULT_IMAGE["fourgon"]}
