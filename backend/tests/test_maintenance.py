def _tech_id(client, admin):
    users = client.get("/api/users", headers=admin).json()
    return next(u["user_id"] for u in users if u["email"] == "tech1@assetpulse.local")


def test_manager_creates_assigns_and_technician_updates(client, admin, manager, tech):
    tid = _tech_id(client, admin)
    r = client.post("/api/maintenance", headers=manager, json={
        "asset_id": "AST-001", "issue": "Unit test: inspect coupling", "priority": "high",
        "assigned_technician": tid, "scheduled_date": "2026-12-20"})
    assert r.status_code == 201
    mid = r.json()["maintenance_id"]
    assert r.json()["technician_name"]

    # technician can progress their own task...
    u = client.put(f"/api/maintenance/{mid}", headers=tech, json={"status": "completed", "action_taken": "Done", "cost": 120, "downtime_hours": 2})
    assert u.status_code == 200 and u.json()["status"] == "completed" and u.json()["completion_date"]
    # ...but cannot re-prioritise or reassign
    assert client.put(f"/api/maintenance/{mid}", headers=tech, json={"priority": "low"}).status_code == 403
    assert client.delete(f"/api/maintenance/{mid}", headers=tech).status_code == 403
    assert client.delete(f"/api/maintenance/{mid}", headers=manager).status_code == 200


def test_technician_sees_only_assigned_tasks(client, admin, tech):
    tid = _tech_id(client, admin)
    items = client.get("/api/maintenance?page_size=200", headers=tech).json()["items"]
    assert items and all(t["assigned_technician"] == tid for t in items)


def test_technician_cannot_update_others_task(client, admin, tech):
    all_tasks = client.get("/api/maintenance?page_size=200", headers=admin).json()["items"]
    other = next(t for t in all_tasks if t["assigned_technician"] != _tech_id(client, admin))
    assert client.put(f"/api/maintenance/{other['maintenance_id']}", headers=tech, json={"status": "completed"}).status_code == 403


def test_create_task_validation(client, manager):
    assert client.post("/api/maintenance", headers=manager, json={"asset_id": "NOPE-1", "issue": "x" * 5, "scheduled_date": "2026-12-20"}).status_code == 404
    assert client.post("/api/maintenance", headers=manager, json={"asset_id": "AST-001", "issue": "ab", "scheduled_date": "2026-12-20"}).status_code == 422


def test_deleting_a_technician_unassigns_open_tasks(client, admin, manager):
    uid = client.post("/api/users", headers=admin, json={
        "name": "Temp Tech", "email": "temp@assetpulse.local", "password": "Temp@12345", "role": "technician"}).json()["user_id"]
    mid = client.post("/api/maintenance", headers=manager, json={
        "asset_id": "AST-001", "issue": "Unit test: orphan", "assigned_technician": uid, "scheduled_date": "2026-12-20"}).json()["maintenance_id"]
    assert client.delete(f"/api/users/{uid}", headers=admin).status_code == 200
    assert client.get(f"/api/maintenance/{mid}", headers=manager).json()["assigned_technician"] is None
    # a task saved before this fix may still hold the deleted id: editing it must work, a new unknown id must not
    from app.database import get_db
    get_db().maintenance.update_one({"maintenance_id": mid}, {"$set": {"assigned_technician": uid}})
    assert client.put(f"/api/maintenance/{mid}", headers=manager, json={"priority": "low", "assigned_technician": uid}).status_code == 200
    assert client.put(f"/api/maintenance/{mid}", headers=manager, json={"assigned_technician": "nobody"}).status_code == 422
    client.delete(f"/api/maintenance/{mid}", headers=manager)
