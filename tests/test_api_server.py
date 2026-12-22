"""Automated FastAPI endpoint verification tests for RexForge Web Console backend."""

from __future__ import annotations

from fastapi.testclient import TestClient

from rex_forge.api.server import app

client = TestClient(app)


def test_api_overview_decision_tree_and_assets() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200

    tree = client.get("/api/decision-tree").json()
    assert len(tree["nodes"]) >= 3
    latest = tree["nodes"][-1]
    assert latest["all_passed"] is True
    assert latest["gate_stage"] == "READY_FOR_HOTFIRE"
    assert latest["counts"]["PASS"] == 32

    detail = client.get(f"/api/iterations/{latest['id']}/detail").json()
    assert detail["matrix"]["all_passed"] is True
    assert detail["cfd_nozzle"]["mach_diamond_count"] >= 2
    assert 4750.0 <= detail["cfd_nozzle"]["thrust_cfd_n"] <= 5250.0
    assert detail["cfd_injector"]["maldistribution_pct"] <= 5.0
    assert detail["dfm"]["total_bom_cost_usd"] <= 2500.0

    # Verify all 7 GLB CAD parts and all 8 simulation/render PNGs return HTTP 200 OK
    for part in detail["cad_manifest"]["parts"]:
        g = client.get(f"/api/iterations/{latest['id']}/cad/{part['name']}.glb")
        assert g.status_code == 200
        assert len(g.content) > 1000

    assert len(detail["images"]) == 8
    for img_key, img_url in detail["images"].items():
        img_resp = client.get(img_url)
        assert img_resp.status_code == 200, f"Image {img_key} at {img_url} failed"
        assert img_resp.headers["content-type"] == "image/png"
        assert len(img_resp.content) > 5000
