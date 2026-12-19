"""Gemini API integration service for multimodal promotional content generation."""

import base64
import json
from typing import Any, Dict, Optional

import httpx

from app.config import settings


GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiServiceError(Exception):
    """Domain exception raised when Gemini API fails or returns unusable output."""

    def __init__(
        self,
        message: str,
        error_code: str = "AI_SERVICE_ERROR",
        status_code: int = 502,
        detail: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.detail = detail


_RESPONSE_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "is_relevant": {
            "type": "BOOLEAN",
            "description": "True jika gambar berkaitan dengan kopi, minuman, menu kafe, suasana kedai kopi, atau konten marketing/viral untuk brand Starbud. False jika di luar konteks marketing Starbud.",
        },
        "relevance_reason": {
            "type": "STRING",
            "description": "Alasan singkat dalam bahasa Indonesia jika gambar ditolak karena tidak berkaitan dengan marketing Starbud.",
        },
        "caption": {
            "type": "STRING",
            "description": "Satu caption marketing/viral terbaik untuk Starbud yang langsung siap posting.",
        },
    },
    "required": ["is_relevant", "relevance_reason", "caption"],
}


def _build_prompt() -> str:
    """Construct a structured prompt strictly scoped to Starbud marketing captions."""
    return (
        "Kamu adalah asisten copywriting marketing dan konten viral khusus untuk brand kopi/kafe bernama Starbud.\n"
        "Tugasmu:\n"
        "1. Amati gambar yang diunggah secara objektif.\n"
        "2. Tentukan apakah gambar tersebut berkaitan dengan marketing Starbud (misalnya: kopi, minuman, makanan/pastry pendamping kopi, cup/produk kopi, suasana kafe/nongkrong, promo kedai kopi, atau ide konten viral seputar kopi/Starbud).\n\n"
        "Aturan Ketat:\n"
        "- Jika gambar TIDAK berkaitan dengan kopi, kafe, atau marketing Starbud (contoh: pemandangan danau/alam/camping tanpa kopi, background Zoom, screenshot aplikasi, kendaraan, dokumen, hewan, atau objek lain di luar konteks Starbud):\n"
        "  * Set `is_relevant` = false.\n"
        "  * Isi `relevance_reason` dengan pesan jelas: \"Gambar tersebut tidak berkaitan dengan marketing Starbud karena gambar hanya menampilkan ...\"\n"
        "  * Isi `caption` dengan string kosong \"\".\n"
        "- Jika gambar BERKAITAN dengan kopi, minuman/menu kafe, atau marketing/konten viral Starbud:\n"
        "  * Set `is_relevant` = true dan `relevance_reason` = \"\".\n"
        "  * Langsung buat 1 caption marketing/viral terbaik untuk Starbud yang menarik, natural dalam bahasa Indonesia, dan siap posting.\n"
        "  * Sertakan hashtag yang relevan (termasuk #Starbud) langsung di akhir caption.\n"
        "  * Jangan berikan pilihan, penjelasan, atau rekomendasi tambahan—cukup 1 caption siap posting.\n\n"
        "Kembalikan HANYA JSON sesuai skema yang ditentukan."
    )


async def generate_content_ideas(
    image_bytes: bytes,
    mime_type: str,
) -> Dict[str, Any]:
    """Send uploaded image to Gemini and return a single ready-to-post caption."""
    if not settings.gemini_api_key:
        raise GeminiServiceError(
            message="Konfigurasi API key Gemini belum diatur di server.",
            error_code="API_KEY_MISSING",
            status_code=500,
        )

    endpoint = (
        f"{GEMINI_API_BASE}/{settings.gemini_model}:generateContent"
        f"?key={settings.gemini_api_key}"
    )

    encoded_image = base64.b64encode(image_bytes).decode("utf-8")
    prompt = _build_prompt()

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "inlineData": {
                            "mimeType": mime_type,
                            "data": encoded_image,
                        }
                    },
                    {"text": prompt},
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.7,
            "responseMimeType": "application/json",
            "responseSchema": _RESPONSE_SCHEMA,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=settings.gemini_timeout_seconds) as client:
            response = await client.post(endpoint, json=payload)
    except httpx.TimeoutException as exc:
        raise GeminiServiceError(
            message="Layanan AI membutuhkan waktu terlalu lama untuk merespons. Silakan coba lagi.",
            error_code="AI_TIMEOUT",
            status_code=504,
            detail=str(exc),
        ) from exc
    except httpx.RequestError as exc:
        raise GeminiServiceError(
            message="Gagal terhubung ke layanan Gemini API. Periksa koneksi internet server.",
            error_code="AI_CONNECTION_ERROR",
            status_code=502,
            detail=str(exc),
        ) from exc

    if response.status_code == 429:
        raise GeminiServiceError(
            message="Batas kuota atau kecepatan permintaan Gemini API telah tercapai. Coba beberapa saat lagi.",
            error_code="RATE_LIMIT_EXCEEDED",
            status_code=429,
            detail=response.text[:300],
        )

    if response.status_code in (401, 403):
        raise GeminiServiceError(
            message="API key Gemini tidak valid atau tidak memiliki izin akses.",
            error_code="AI_AUTH_ERROR",
            status_code=502,
            detail=response.text[:300],
        )

    if response.status_code >= 400:
        raise GeminiServiceError(
            message="Terjadi kesalahan saat memproses permintaan di layanan Gemini API.",
            error_code="AI_SERVICE_ERROR",
            status_code=502,
            detail=f"HTTP {response.status_code}: {response.text[:300]}",
        )

    try:
        body = response.json()
        raw_text = body["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise GeminiServiceError(
            message="Respons dari layanan AI tidak sesuai format yang diharapkan.",
            error_code="AI_INVALID_RESPONSE",
            status_code=502,
            detail=str(exc),
        ) from exc

    if parsed.get("is_relevant") is False:
        reason = parsed.get("relevance_reason") or (
            "Gambar tersebut tidak berkaitan dengan topik atau brand promosi yang dimasukkan."
        )
        raise GeminiServiceError(
            message=reason,
            error_code="IRRELEVANT_IMAGE",
            status_code=400,
        )

    if not str(parsed.get("caption", "")).strip():
        raise GeminiServiceError(
            message="Layanan AI tidak menghasilkan caption.",
            error_code="AI_EMPTY_OUTPUT",
            status_code=502,
        )

    return parsed
