"""Tests for FastAPI endpoints, input validation, and error handling."""

from io import BytesIO
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.services.gemini_service import GeminiServiceError


client = TestClient(app)


def _make_sample_png() -> bytes:
    """Create a valid in-memory PNG image for upload tests."""
    buf = BytesIO()
    img = Image.new("RGB", (64, 64), color=(120, 80, 40))
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_health_check() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model"] == "gemini-3.5-flash-lite"
    assert body["api_key_configured"] is True


def test_reject_invalid_file_type() -> None:
    response = client.post(
        "/api/v1/content-ideas/generate",
        files={"image": ("notes.txt", b"bukan gambar", "text/plain")},
    )
    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False
    assert body["error_code"] == "INVALID_FILE_TYPE"


def test_reject_corrupted_image() -> None:
    response = client.post(
        "/api/v1/content-ideas/generate",
        files={"image": ("broken.png", b"not-a-real-png", "image/png")},
    )
    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False
    assert body["error_code"] == "INVALID_IMAGE"


def test_generate_caption_success_mocked() -> None:
    mocked_ai_output = {
        "is_relevant": True,
        "relevance_reason": "",
        "caption": "Akhir pekan makin nikmat ditemani segelas kopi susu! #kopisusu",
    }

    with patch(
        "app.main.generate_content_ideas",
        new=AsyncMock(return_value=mocked_ai_output),
    ):
        response = client.post(
            "/api/v1/content-ideas/generate",
            files={"image": ("kopi.png", _make_sample_png(), "image/png")},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert "kopi susu" in body["data"]["caption"].lower()


def test_rate_limit_error_mapped_cleanly() -> None:
    with patch(
        "app.main.generate_content_ideas",
        new=AsyncMock(
            side_effect=GeminiServiceError(
                message="Batas kuota Gemini API tercapai.",
                error_code="RATE_LIMIT_EXCEEDED",
                status_code=429,
            )
        ),
    ):
        response = client.post(
            "/api/v1/content-ideas/generate",
            files={"image": ("kopi.png", _make_sample_png(), "image/png")},
        )

    assert response.status_code == 429
    body = response.json()
    assert body["success"] is False
    assert body["error_code"] == "RATE_LIMIT_EXCEEDED"


def test_irrelevant_image_rejected() -> None:
    with patch(
        "app.main.generate_content_ideas",
        new=AsyncMock(
            side_effect=GeminiServiceError(
                message="Gambar tersebut hanya menampilkan background virtual Zoom.",
                error_code="IRRELEVANT_IMAGE",
                status_code=400,
            )
        ),
    ):
        response = client.post(
            "/api/v1/content-ideas/generate",
            files={"image": ("zoom.png", _make_sample_png(), "image/png")},
        )

    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False
    assert body["error_code"] == "IRRELEVANT_IMAGE"
