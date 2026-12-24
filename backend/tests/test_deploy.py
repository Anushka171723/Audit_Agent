"""Deployment readiness: one process serving the built frontend and the API, fail-fast production config,
the public /health check, graceful behaviour without Tesseract, and the manual demo seed."""
import io

import pytest
from fastapi.testclient import TestClient

from audit_agent.api.batches import _load_samples_once  # noqa: F401  (the seed shares this loader)
from audit_agent.config import ConfigError, check_production_env, is_production
from audit_agent.extraction import ocr as ocr_module
from audit_agent.extraction.ocr import OCR_UNAVAILABLE_MESSAGE, OcrUnavailable
from audit_agent.main import app_factory, create_app
from audit_agent.seed_demo import main as seed_main, seed
from tests.conftest import TEST_USER, make_logged_in_client
from tests.factories import clean_invoice
from tests.test_api_basic import upload

SECRET_VALUE = "s3cr3t-value-that-must-never-appear-in-messages-0123456789"


@pytest.fixture()
def dist(tmp_path):
    d = tmp_path / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text("<!doctype html><title>Invoice Audit</title><div id=root></div>", encoding="utf-8")
    (d / "assets" / "app.js").write_text("console.log('app')", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("outside the build folder", encoding="utf-8")
    return d


@pytest.fixture()
def served(container, dist):
    from dataclasses import replace
    container.settings = replace(container.settings, frontend_dist=dist)
    return TestClient(create_app(container))


# ------------------------------------------------------------------ serving the built frontend
def test_index_is_served_at_the_root(served):
    r = served.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"] and "Invoice Audit" in r.text


def test_built_assets_are_served(served):
    r = served.get("/assets/app.js")
    assert r.status_code == 200 and "console.log" in r.text


def test_client_side_routes_fall_back_to_index(served):
    for path in ("/inbox", "/invoices/abc123", "/login", "/vendors/some-vendor"):
        r = served.get(path)
        assert r.status_code == 200 and "<div id=root>" in r.text, path


def test_a_missing_asset_is_a_404_not_the_page(served):
    r = served.get("/assets/gone.js")
    assert r.status_code == 404 and "<div id=root>" not in r.text


def test_api_routes_keep_priority_over_the_fallback(served):
    assert served.get("/api/health").json()["status"] == "ok"          # real API route, not index.html
    assert served.get("/api/invoices").status_code == 401              # protected route still protected
    r = served.get("/api/no-such-route")
    assert r.status_code == 404 and "<div id=root>" not in r.text      # an unknown API path is a 404, not the page
    assert served.get("/openapi.json").status_code == 200


def test_login_and_session_work_through_the_single_service(served):
    c = make_logged_in_client(served.app)
    assert c.get("/api/auth/me").json()["email"] == TEST_USER["email"]
    assert c.get("/api/invoices").status_code == 200
    assert "<div id=root>" in c.get("/dashboard-like/path").text


def test_files_outside_the_build_folder_are_never_served(served):
    for path in ("/%2e%2e/secret.txt", "/..%2fsecret.txt", "/assets/..%2f..%2fsecret.txt"):
        r = served.get(path)
        assert "outside the build folder" not in r.text, path


def test_without_a_build_the_api_runs_alone(client):
    assert client.get("/").status_code == 404                           # local dev: Vite serves the pages
    assert client.get("/api/health").status_code == 200


# ------------------------------------------------------------------ /health
def test_health_is_public_and_reports_the_database(anon_client):
    r = anon_client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "yes", "ocr": r.json()["ocr"]} and r.json()["ocr"] in ("yes", "no")


def test_health_says_so_when_the_database_is_unreachable(app, container, monkeypatch):
    def down(*a, **k):
        raise RuntimeError("mongodb://user:pw@host/secret-connection-detail")
    monkeypatch.setattr(container.repo.db, "command", down)
    r = TestClient(app).get("/health")
    assert r.status_code == 200 and r.json()["status"] == "degraded" and r.json()["database"] == "no"
    assert "mongodb" not in r.text and "secret" not in r.text


# ------------------------------------------------------------------ production config fails fast
FULL = {"RENDER": "true", "MONGODB_URI": "mongodb://u:" + SECRET_VALUE + "@h/db", "GROQ_API_KEY": "gsk_" + SECRET_VALUE,
        "JWT_SECRET": SECRET_VALUE, "COOKIE_SECURE": "true"}


def test_production_is_detected_from_render_or_app_env():
    assert is_production({"RENDER": "true"}) and is_production({"APP_ENV": "Production"})
    assert not is_production({}) and not is_production({"APP_ENV": "development"})


def test_nothing_is_required_outside_production():
    check_production_env({})                       # local dev and tests keep working with no settings at all


def test_complete_production_settings_pass():
    check_production_env(FULL)


@pytest.mark.parametrize("name", ["MONGODB_URI", "GROQ_API_KEY", "JWT_SECRET", "COOKIE_SECURE"])
def test_each_missing_production_setting_is_named(name):
    env = {k: v for k, v in FULL.items() if k != name}
    with pytest.raises(ConfigError) as error:
        check_production_env(env)
    assert name in str(error.value)


def test_an_empty_value_counts_as_missing_and_all_are_listed():
    with pytest.raises(ConfigError) as error:
        check_production_env({"RENDER": "true", "JWT_SECRET": "   "})
    message = str(error.value)
    assert all(n in message for n in ("MONGODB_URI", "GROQ_API_KEY", "JWT_SECRET", "COOKIE_SECURE"))


def test_a_weak_jwt_secret_is_rejected_without_echoing_it():
    with pytest.raises(ConfigError) as error:
        check_production_env({**FULL, "JWT_SECRET": "short"})
    assert "JWT_SECRET is too short" in str(error.value) and "short\"" not in str(error.value)


def test_error_messages_never_contain_setting_values():
    with pytest.raises(ConfigError) as error:
        check_production_env({**FULL, "JWT_SECRET": "x" * 5, "MONGODB_URI": ""})
    assert SECRET_VALUE not in str(error.value)


def test_app_factory_exits_with_one_plain_line_when_production_is_misconfigured(monkeypatch):
    for name in ("MONGODB_URI", "GROQ_API_KEY", "JWT_SECRET", "COOKIE_SECURE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_" + SECRET_VALUE)
    with pytest.raises(SystemExit) as exit_:
        app_factory()
    message = str(exit_.value)
    assert "MONGODB_URI" in message and "JWT_SECRET" in message and SECRET_VALUE not in message


# ------------------------------------------------------------------ OCR without Tesseract
def _png_bytes():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), "white").save(buf, "PNG")
    return buf.getvalue()


def _tesseract_gone(monkeypatch):
    import pytesseract

    def missing(*a, **k):
        raise pytesseract.TesseractNotFoundError()
    monkeypatch.setattr(pytesseract, "image_to_string", missing)


def test_image_ocr_reports_unavailable_instead_of_crashing(monkeypatch, tmp_path):
    _tesseract_gone(monkeypatch)
    path = tmp_path / "scan.png"
    path.write_bytes(_png_bytes())
    with pytest.raises(OcrUnavailable) as error:
        ocr_module.extract_text_from_image(str(path))
    assert "text" in str(error.value) and "PDF" in str(error.value)


def test_text_pdfs_need_no_tesseract(monkeypatch, tmp_path):
    import fitz
    _tesseract_gone(monkeypatch)
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "Acme Invoice 42 Total 100")
    path = tmp_path / "text.pdf"
    doc.save(str(path))
    assert "Acme Invoice 42" in ocr_module.extract_text_from_image(str(path))


def test_upload_of_an_image_without_ocr_gets_a_clear_503_not_a_server_error(client, container):
    def no_ocr(path):
        raise OcrUnavailable()
    container.audit.deps.ocr = no_ocr
    r = client.post("/api/invoices/audit", files={"file": ("photo.png", _png_bytes(), "image/png")})
    assert r.status_code == 503
    assert r.json()["detail"] == OCR_UNAVAILABLE_MESSAGE and "text" in r.json()["detail"]


def test_batch_rows_carry_the_same_message(client, container):
    def no_ocr(path):
        raise OcrUnavailable()
    container.audit.deps.ocr = no_ocr
    r = client.post("/api/batches", files=[("files", ("a.png", _png_bytes(), "image/png"))])
    assert r.status_code == 200
    errors = [i.get("error") for i in r.json()["items"]]
    assert errors and OCR_UNAVAILABLE_MESSAGE in errors[0]


def test_json_ocr_path_is_unchanged(client):
    assert upload(client, clean_invoice()).status_code == 200


# ------------------------------------------------------------------ demo seed (manual only)
def test_seed_creates_the_account_and_loads_samples_once(container):
    first = seed(container, email="demo@example.test", password="a-demo-password-1")
    assert first == {"user": "created", "samples": "loaded"}
    assert container.repo.count_invoices(is_sample=True) == 10
    second = seed(container, email="demo@example.test", password="something-else-entirely")
    assert second == {"user": "exists", "samples": "already loaded"}
    assert container.repo.count_invoices(is_sample=True) == 10            # not loaded twice


def test_seeded_user_can_log_in_and_a_second_run_does_not_change_the_password(app, container):
    seed(container, email="demo@example.test", password="a-demo-password-1")
    seed(container, email="demo@example.test", password="a-different-password")
    c = TestClient(app)
    assert c.post("/api/auth/login", json={"email": "demo@example.test", "password": "a-different-password"}).status_code == 401
    assert c.post("/api/auth/login", json={"email": "demo@example.test", "password": "a-demo-password-1"}).status_code == 200


def test_seed_refuses_to_run_without_credentials_in_the_environment(monkeypatch, capsys):
    monkeypatch.delenv("DEMO_EMAIL", raising=False)
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    assert seed_main() == 2
    assert "no default password" in capsys.readouterr().err.lower()


def test_seed_refuses_the_in_memory_store(monkeypatch, capsys):
    monkeypatch.setenv("DEMO_EMAIL", "demo@example.test")
    monkeypatch.setenv("DEMO_PASSWORD", "a-demo-password-1")
    monkeypatch.setenv("MONGODB_URI", "")
    assert seed_main() == 2
    out = capsys.readouterr()
    assert "MONGODB_URI" in out.err and "a-demo-password-1" not in out.err + out.out


def test_seed_never_prints_the_password(container, monkeypatch, capsys):
    import audit_agent.seed_demo as mod
    monkeypatch.setenv("DEMO_EMAIL", "demo@example.test")
    monkeypatch.setenv("DEMO_PASSWORD", "a-demo-password-1")
    monkeypatch.setenv("MONGODB_URI", "mongodb://unused.invalid")
    monkeypatch.setattr(mod, "build_container", lambda settings: container)
    assert mod.main() == 0
    out = capsys.readouterr()
    assert "a-demo-password-1" not in out.out + out.err and "Demo account: created" in out.out


def test_weak_demo_password_is_reported_not_swallowed(container):
    from audit_agent.auth import AuthError
    with pytest.raises(AuthError):
        seed(container, email="demo@example.test", password="short")
