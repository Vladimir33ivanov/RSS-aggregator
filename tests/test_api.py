import tempfile

from fastapi.testclient import TestClient

from app.dependencies import get_source_repository
from app.infrastructure.source_repository import FileSourceRepository
from app.main import app


_tmp_sources_file = tempfile.NamedTemporaryFile(delete=False, suffix=".txt")
_tmp_sources_file.close()
_test_repository = FileSourceRepository(path=_tmp_sources_file.name)


def _test_source_repository() -> FileSourceRepository:
    """Один и тот же временный репозиторий на весь тестовый прогон, чтобы не
    писать в реальный sources.txt проекта и чтобы данные не терялись между
    запросами внутри одного теста."""
    return _test_repository


app.dependency_overrides[get_source_repository] = _test_source_repository

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_add_and_list_sources():
    response = client.post(
        "/sources",
        json={"url": "https://example.com/rss", "name": "Example", "category": "tech"},
    )
    assert response.status_code == 200

    response = client.get("/sources")
    assert response.status_code == 200
    assert any(s["url"] == "https://example.com/rss" for s in response.json())


def test_delete_source():
    response = client.post(
        "/sources",
        json={"url": "https://to-delete.example/rss", "name": "ToDelete"},
    )
    source_id = response.json()["id"]

    response = client.delete(f"/sources/{source_id}")
    assert response.status_code == 200

    response = client.get("/sources")
    assert all(s["url"] != "https://to-delete.example/rss" for s in response.json())


def test_delete_unknown_source_returns_404():
    response = client.delete("/sources/999999")
    assert response.status_code == 404


def test_add_duplicate_source_returns_409():
    payload = {"url": "https://dup-api.example/rss", "name": "Dup"}
    first = client.post("/sources", json=payload)
    assert first.status_code == 200

    second = client.post("/sources", json=payload)
    assert second.status_code == 409


def test_list_sources_filtered_by_category():
    client.post(
        "/sources",
        json={"url": "https://sport.example/rss", "name": "Sport", "category": "sport"},
    )

    response = client.get("/sources", params={"category": "sport"})

    assert response.status_code == 200
    body = response.json()
    assert all(s["category"] == "sport" for s in body)
    assert any(s["url"] == "https://sport.example/rss" for s in body)


def test_add_source_without_name_returns_422():
    response = client.post(
        "/sources",
        json={"url": "https://example.com/rss"},
    )

    assert response.status_code == 422
