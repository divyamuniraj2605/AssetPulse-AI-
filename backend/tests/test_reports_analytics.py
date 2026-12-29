def test_dashboard_summary(client, tech):
    s = client.get("/api/analytics/summary", headers=tech).json()
    assert s["total_assets"] >= 15 and set(s["condition_distribution"]) == {"Healthy", "Warning", "Critical", "Unknown"}
    assert sum(s["condition_distribution"].values()) == s["total_assets"]


def test_analytics_endpoints(client, tech):
    assert client.get("/api/analytics/maintenance-by-month", headers=tech).json()
    assert client.get("/api/analytics/fault-categories", headers=tech).json()
    assert client.get("/api/analytics/downtime-by-asset", headers=tech).json()
    assert client.get("/api/analytics/fleet-trend?days=30", headers=tech).json()


def test_generate_and_download_reports(client, manager, tech):
    assert client.post("/api/reports/generate", headers=tech, json={"report_type": "asset_health"}).status_code == 403
    for rtype in ("monthly_maintenance", "asset_health", "downtime_cost"):
        r = client.post("/api/reports/generate", headers=manager, json={"report_type": rtype})
        assert r.status_code == 201, r.text
        rep = r.json()
        assert "Executive summary" in rep["content_md"] and "model estimates" in rep["content_md"]
        d = client.get(f"/api/reports/{rep['report_id']}/download", headers=manager)
        assert d.status_code == 200 and d.headers["content-disposition"].startswith("attachment")
        p = client.get(f"/api/reports/{rep['report_id']}/download?format=pdf", headers=manager)
        assert p.status_code == 200 and p.headers["content-type"] == "application/pdf" and p.content.startswith(b"%PDF")
    assert len(client.get("/api/reports", headers=manager).json()) >= 3


def test_monthly_report_numbers_match_database(client, manager):
    from app.database import get_db
    rep = client.post("/api/reports/generate", headers=manager, json={"report_type": "monthly_maintenance", "month": "2026-11"}).json()
    n = sum(1 for t in get_db().maintenance.find({}) if t["scheduled_date"].strftime("%Y-%m") == "2026-11")
    assert rep["data"]["tasks_scheduled"] == n


def test_report_month_validation(client, manager):
    assert client.post("/api/reports/generate", headers=manager, json={"report_type": "monthly_maintenance", "month": "2026-13"}).status_code == 422


def test_pdf_survives_unusual_text():
    from app.services.pdf_service import report_pdf
    md = "# T\n## Executive summary\nA <b> & \u20b9500 \u2265 10 \u2014 \u0939\u093f\n- one\n* two\n\n| A | B |\n|---|---|\n| x | 1 |\n| y |\n\n---\n_note_"
    assert report_pdf({"title": "T & \u0939", "report_id": "RPT-1", "content_md": md}).startswith(b"%PDF")
