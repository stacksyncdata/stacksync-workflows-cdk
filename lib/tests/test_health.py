"""GET /health: 200 only when every module loaded completely, the answer Cloud Run's startup probe waits for."""

from __future__ import annotations

from pathlib import Path

from stacksync_cdk import create_app

TEMPLATE_CONNECTOR = Path(__file__).resolve().parents[2] / "templates" / "connector"
SECRET_VALUE = "s3cr3t-value-never-reported"


def test_the_connector_template_is_healthy():
    """Why: every new connector starts from this template; if it answered 503 no new connector could ever deploy.
    Covers the real template on disk, not a fixture. Add no more: the failure is the next test."""
    response = create_app(str(TEMPLATE_CONNECTOR)).test_client().get("/health")
    assert (response.status_code, response.get_json()) == (200, {"data": {"status": "healthy"}})


def test_a_config_py_that_fails_to_load_answers_503_with_its_error_type_only(connector_root: Path):
    """Why: a broken config.py is survived (the module falls back to the default config, so its name, description
    and credentials setting are wrong) and nothing else would stop that revision from taking traffic. Covers the
    503, the check named after the module, and the reason being the exception TYPE, never its message (which
    quotes a secret here). Add no more: a handler that fails to import stops the app before it serves."""
    config_path = connector_root / "modules" / "create_records" / "v1" / "config.py"
    config_path.write_text(f'raise RuntimeError("api_key={SECRET_VALUE}")\n', encoding="utf-8")

    response = create_app(str(connector_root)).test_client().get("/health")

    assert response.status_code == 503
    assert response.get_json() == {
        "data": {
            "status": "unhealthy",
            "failed_checks": [{"check": "module_config:create_records/v1", "reason": "RuntimeError"}],
        }
    }
    assert SECRET_VALUE not in response.get_data(as_text=True)
