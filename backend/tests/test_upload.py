import io

CSV = (b"asset_id,timestamp,temperature,vibration,pressure,rotational_speed,current,operating_hours\n"
       b"AST-002,2026-12-10 08:00,64.1,2.2,83.9,2890,14.3,4100\n"
       b"AST-002,2026-12-10 08:00,64.1,2.2,83.9,2890,14.3,4100\n"
       b"AST-002,2026-12-11 08:00,,2.3,83.5,2885,14.4,4120\n"
       b"NOPE-9,2026-12-11 08:00,64,2.2,83,2890,14,100\n")


def test_upload_readings_runs_etl_and_loads(client, manager):
    before = client.get("/api/assets/AST-002/readings?limit=1000", headers=manager).json()
    r = client.post("/api/data/upload", headers=manager, data={"dataset_type": "readings"},
                    files={"file": ("new_readings.csv", io.BytesIO(CSV), "text/csv")})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["etl"]["duplicates_removed"] == 1 and body["etl"]["missing_values_filled"] >= 0
    assert body["load"]["skipped_unknown_assets"] == 1 and "NOPE-9" in body["load"]["unknown_assets"]
    after = client.get("/api/assets/AST-002/readings?limit=1000", headers=manager).json()
    assert len(after) == len(before) + 2
    # uploading the same file again must update, not duplicate
    again = client.post("/api/data/upload", headers=manager, data={"dataset_type": "readings"},
                        files={"file": ("new_readings.csv", io.BytesIO(CSV), "text/csv")}).json()
    assert again["load"]["inserted"] == 0 and again["load"]["updated"] == 2


def test_upload_rejects_bad_input(client, manager, tech):
    f = lambda name, data: {"file": (name, io.BytesIO(data), "text/csv")}  # noqa: E731
    assert client.post("/api/data/upload", headers=tech, data={"dataset_type": "readings"}, files=f("a.csv", CSV)).status_code == 403
    assert client.post("/api/data/upload", headers=manager, data={"dataset_type": "readings"}, files=f("a.txt", CSV)).status_code == 422
    assert client.post("/api/data/upload", headers=manager, data={"dataset_type": "weird"}, files=f("a.csv", CSV)).status_code == 422
    missing = client.post("/api/data/upload", headers=manager, data={"dataset_type": "readings"}, files=f("a.csv", b"asset_id,timestamp\nA,2026-01-01\n"))
    assert missing.status_code == 422 and "Missing required column" in missing.json()["detail"]


def test_upload_assets_and_history(client, manager):
    csv = b"asset_id,asset_name,machine_type\nUP-001,Uploaded Fan,Cooling Fan\n"
    r = client.post("/api/data/upload", headers=manager, data={"dataset_type": "assets"}, files={"file": ("assets.csv", io.BytesIO(csv), "text/csv")})
    assert r.status_code == 201 and r.json()["load"]["inserted"] == 1
    assert client.get("/api/assets/UP-001", headers=manager).status_code == 200
    assert len(client.get("/api/data/uploads", headers=manager).json()) >= 1
