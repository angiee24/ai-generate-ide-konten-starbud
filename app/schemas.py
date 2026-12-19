"""Pydantic schemas for request validation, API responses, and error contracts."""

from typing import Optional
from pydantic import BaseModel, Field


class ContentIdeaData(BaseModel):
    """Payload containing the generated caption."""

    caption: str = Field(..., description="Caption siap pakai sesuai gambar yang diunggah")


class ResponseMeta(BaseModel):
    """Metadata about the AI generation call."""

    model: str = Field(..., description="Nama model Gemini yang digunakan")


class GenerateContentSuccessResponse(BaseModel):
    """Standard success response wrapper."""

    success: bool = True
    message: str = "Berhasil menghasilkan caption."
    data: ContentIdeaData
    meta: ResponseMeta


class ErrorResponse(BaseModel):
    """Standard error response wrapper for predictable backend integration."""

    success: bool = False
    error_code: str = Field(..., description="Kode error mesin (mis. INVALID_IMAGE, RATE_LIMIT_EXCEEDED)")
    message: str = Field(..., description="Pesan error yang jelas untuk pengguna")
    detail: Optional[str] = Field(None, description="Detail teknis tambahan untuk debugging")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"
    service: str = "ai-generate-ide-konten"
    model: str
    api_key_configured: bool
