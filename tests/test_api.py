import pytest

from flotv.server.bootstrap import create_super_admin

VEHICLE = {"plate": "lt 101 aa", "model": "Toyota Hilux", "vtype": "pickup", "year": 2022, "mileage": 1000}


def new_vehicle(client, h, **kw):
    r = client.post("/vehicles", json=VEHICLE | kw, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


# --- comptes et droits -------------------------------------------------------------------

def test_account_must_be_validated_before_login(client, sa):
    client.post("/auth/register", json={"username": "ana", "full_name": "Ana", "password": "pw"})
    r = client.post("/auth/login", json={"username": "ana", "password": "pw"})
    assert r.status_code == 403 and "attente" in r.json()["detail"]
    uid = next(u["id"] for u in client.get("/users", headers=sa).json() if u["username"] == "ana")
    client.post(f"/users/{uid}/decision", json={"approve": True}, headers=sa)
    r = client.post("/auth/login", json={"username": "ana", "password": "pw"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "ADMIN"
    assert "password_hash" not in r.json()["user"]


def test_refused_account_cannot_login(client, sa):
    client.post("/auth/register", json={"username": "bob", "full_name": "Bob", "password": "pw"})
    uid = next(u["id"] for u in client.get("/users", headers=sa).json() if u["username"] == "bob")
    client.post(f"/users/{uid}/decision", json={"approve": False}, headers=sa)
    r = client.post("/auth/login", json={"username": "bob", "password": "pw"})
    assert r.status_code == 403 and "refusé" in r.json()["detail"]


def test_wrong_password_and_duplicate_username(client, sa):
    assert client.post("/auth/login", json={"username": "boss", "password": "nope"}).status_code == 401
    r = client.post("/auth/register", json={"username": "boss", "full_name": "X", "password": "pw"})
    assert r.status_code == 409


def test_only_one_super_admin(client, sa):
    with pytest.raises(ValueError):
        create_super_admin("boss2", "Autre", "pw")


def test_super_admin_cannot_be_refused(client, sa):
    me = next(u for u in client.get("/users", headers=sa).json() if u["role"] == "SUPER_ADMIN")
    r = client.post(f"/users/{me['id']}/decision", json={"approve": False}, headers=sa)
    assert r.status_code == 400
    assert client.get("/vehicles", headers=sa).status_code == 200  # toujours connecté et actif


def test_admin_cannot_use_super_admin_routes(client, admin):
    for path in ("/users", "/devices"):
        assert client.get(path, headers=admin).status_code == 403


def test_protected_routes_need_a_token(client):
    for path in ("/vehicles", "/maintenance", "/journeys", "/stats", "/users"):
        assert client.get(path).status_code == 401
    assert client.get("/vehicles", headers={"Authorization": "Bearer faux"}).status_code == 401
    assert client.get("/health").json() == {"ok": True}


# --- véhicules ---------------------------------------------------------------------------

def test_vehicle_crud_by_admin(client, admin):
    v = new_vehicle(client, admin)
    assert v["plate"] == "LT 101 AA" and v["status"] == "EN_SERVICE"  # immatriculation normalisée

    r = client.put(f"/vehicles/{v['id']}", json=VEHICLE | {"mileage": 2500, "status": "EN_PANNE"}, headers=admin)
    assert r.status_code == 200 and r.json()["mileage"] == 2500 and r.json()["status"] == "EN_PANNE"
    assert client.get("/stats", headers=admin).json()["en_panne"] == 1

    assert client.delete(f"/vehicles/{v['id']}", headers=admin).status_code == 200
    assert client.get("/vehicles", headers=admin).json() == []
    assert client.delete(f"/vehicles/{v['id']}", headers=admin).status_code == 404
    assert client.put(f"/vehicles/{v['id']}", json=VEHICLE, headers=admin).status_code == 404


def test_plate_is_unique_even_with_different_case(client, sa):
    new_vehicle(client, sa)
    assert client.post("/vehicles", json=VEHICLE | {"plate": "LT 101 AA"}, headers=sa).status_code == 409
    other = new_vehicle(client, sa, plate="CE 202 BB")
    r = client.put(f"/vehicles/{other['id']}", json=VEHICLE, headers=sa)  # prendre la plaque d'un autre
    assert r.status_code == 409


@pytest.mark.parametrize("bad", [{"vtype": "tank"}, {"status": "CASSE"}, {"mileage": -1}, {"year": 1500}, {"plate": "  "}])
def test_vehicle_validation(client, sa, bad):
    assert client.post("/vehicles", json=VEHICLE | bad, headers=sa).status_code == 422


def test_vehicle_with_history_cannot_be_deleted(client, sa):
    v = new_vehicle(client, sa)
    m = client.post("/maintenance", json={"vehicle_id": v["id"], "kind": "Vidange", "planned_date": "2026-12-10"}, headers=sa).json()
    j = client.post("/journeys", json={"vehicle_id": v["id"], "origin": "Douala", "destination": "Kribi",
                                       "depart_date": "2026-12-11", "distance_km": 160}, headers=sa).json()
    r = client.delete(f"/vehicles/{v['id']}", headers=sa)
    assert r.status_code == 409 and "1 maintenance" in r.json()["detail"] and "1 trajet" in r.json()["detail"]
    client.delete(f"/maintenance/{m['id']}", headers=sa)
    client.delete(f"/journeys/{j['id']}", headers=sa)
    assert client.delete(f"/vehicles/{v['id']}", headers=sa).status_code == 200


# --- maintenances ------------------------------------------------------------------------

def test_maintenance_crud(client, admin):
    v = new_vehicle(client, admin)
    body = {"vehicle_id": v["id"], "kind": "Vidange", "planned_date": "2026-12-10"}
    m = client.post("/maintenance", json=body, headers=admin).json()
    assert m["status"] == "PLANIFIEE" and m["plate"] == "LT 101 AA"

    r = client.put(f"/maintenance/{m['id']}", json=body | {"kind": "Freins", "status": "EN_COURS"}, headers=admin)
    assert r.status_code == 200 and r.json()["kind"] == "Freins" and r.json()["status"] == "EN_COURS"

    assert client.delete(f"/maintenance/{m['id']}", headers=admin).status_code == 200
    assert client.get("/maintenance", headers=admin).json() == []
    assert client.delete(f"/maintenance/{m['id']}", headers=admin).status_code == 404


def test_maintenance_unknown_vehicle(client, sa):
    body = {"vehicle_id": 999, "kind": "Vidange", "planned_date": "2026-12-10"}
    assert client.post("/maintenance", json=body, headers=sa).status_code == 404


@pytest.mark.parametrize("how", ["patch", "put"])
def test_finishing_maintenance_puts_vehicle_back_in_service(client, sa, how):
    v = new_vehicle(client, sa, status="EN_MAINTENANCE")
    body = {"vehicle_id": v["id"], "kind": "Vidange", "planned_date": "2026-12-10", "status": "EN_COURS"}
    m = client.post("/maintenance", json=body, headers=sa).json()
    if how == "patch":
        assert client.patch(f"/maintenance/{m['id']}/done", headers=sa).json()["status"] == "TERMINEE"
    else:
        assert client.put(f"/maintenance/{m['id']}", json=body | {"status": "TERMINEE"}, headers=sa).status_code == 200
    assert client.get("/vehicles", headers=sa).json()[0]["status"] == "EN_SERVICE"


def test_finishing_maintenance_keeps_a_broken_vehicle_broken(client, sa):
    v = new_vehicle(client, sa, status="EN_PANNE")
    m = client.post("/maintenance", json={"vehicle_id": v["id"], "kind": "Diagnostic", "planned_date": "2026-12-10"}, headers=sa).json()
    client.patch(f"/maintenance/{m['id']}/done", headers=sa)
    assert client.get("/vehicles", headers=sa).json()[0]["status"] == "EN_PANNE"


# --- trajets et tableau de bord ----------------------------------------------------------

def test_journey_crud(client, admin):
    v = new_vehicle(client, admin)
    body = {"vehicle_id": v["id"], "origin": "Douala", "destination": "Yaoundé", "depart_date": "2026-12-11", "distance_km": 240}
    j = client.post("/journeys", json=body, headers=admin).json()
    assert j["status"] == "PLANIFIE"
    r = client.put(f"/journeys/{j['id']}", json=body | {"destination": "Bafoussam", "status": "TERMINE"}, headers=admin)
    assert r.status_code == 200 and r.json()["destination"] == "Bafoussam" and r.json()["status"] == "TERMINE"
    assert client.delete(f"/journeys/{j['id']}", headers=admin).status_code == 200
    assert client.get("/journeys", headers=admin).json() == []
    assert client.post("/journeys", json=body | {"distance_km": -5}, headers=admin).status_code == 422


def test_stats(client, sa):
    new_vehicle(client, sa)
    new_vehicle(client, sa, plate="B", status="EN_MAINTENANCE")
    new_vehicle(client, sa, plate="C", status="EN_PANNE")
    s = client.get("/stats", headers=sa).json()
    assert (s["vehicles"], s["en_service"], s["en_maintenance"], s["en_panne"]) == (3, 1, 1, 1)
