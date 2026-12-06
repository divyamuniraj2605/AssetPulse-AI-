def test_list_assets_pagination_and_search(client, admin):
    r = client.get("/api/assets?page=1&page_size=5", headers=admin).json()
    assert r["total"] >= 15 and len(r["items"]) == 5
    s = client.get("/api/assets?q=conveyor", headers=admin).json()
    assert s["total"] >= 1 and all("Conveyor" in a["machine_type"] or "conveyor" in a["asset_name"].lower() for a in s["items"])


def test_filter_by_condition(client, admin):
    r = client.get("/api/assets?condition=Critical", headers=admin).json()
    assert all(a["health"]["condition"] == "Critical" for a in r["items"])


def test_asset_crud_lifecycle(client, admin, manager, tech):
    payload = {"asset_id": "TST-001", "asset_name": "Test Pump", "machine_type": "Centrifugal Pump",
               "location": "Lab", "installation_date": "2024-01-15", "status": "active"}
    assert client.post("/api/assets", headers=tech, json=payload).status_code == 403          # RBAC
    assert client.post("/api/assets", headers=manager, json=payload).status_code == 201
    assert client.post("/api/assets", headers=manager, json=payload).status_code == 409        # duplicate
    got = client.get("/api/assets/tst-001", headers=tech).json()
    assert got["asset_name"] == "Test Pump" and got["reading_count"] == 0
    upd = client.put("/api/assets/TST-001", headers=manager, json={"location": "Lab 2", "status": "inactive"})
    assert upd.status_code == 200 and upd.json()["location"] == "Lab 2"
    assert client.delete("/api/assets/TST-001", headers=manager).status_code == 403          # admin only
    assert client.delete("/api/assets/TST-001", headers=admin).status_code == 200
    assert client.get("/api/assets/TST-001", headers=admin).status_code == 404


def test_asset_validation(client, manager):
    bad = {"asset_id": "bad id!", "asset_name": "x", "machine_type": "Pump"}
    assert client.post("/api/assets", headers=manager, json=bad).status_code == 422


def test_add_reading_and_predict_asset(client, admin, manager):
    client.post("/api/assets", headers=manager, json={"asset_id": "TST-002", "asset_name": "Reading Test", "machine_type": "Electric Motor"})
    reading = {"timestamp": "2026-12-01T08:00:00", "temperature": 64, "vibration": 2.2, "pressure": 83,
               "rotational_speed": 2900, "current": 14.5, "operating_hours": 600}
    assert client.post("/api/ml/predict/asset/TST-002", headers=manager).status_code == 422        # no readings yet
    assert client.post("/api/assets/TST-002/readings", headers=manager, json=reading).status_code == 201
    assert client.post("/api/assets/TST-002/readings", headers=manager, json=reading).status_code == 409
    bad = dict(reading, timestamp="2026-12-02T08:00:00", vibration=9999)
    assert client.post("/api/assets/TST-002/readings", headers=manager, json=bad).status_code == 422
    p = client.post("/api/ml/predict/asset/TST-002", headers=manager)
    assert p.status_code == 200 and p.json()["condition"] in ("Healthy", "Warning", "Critical")
    assert client.get("/api/assets/TST-002", headers=manager).json()["health"]["condition"] == p.json()["condition"]
    client.delete("/api/assets/TST-002", headers=admin)
