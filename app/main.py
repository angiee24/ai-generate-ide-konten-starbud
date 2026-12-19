"""FastAPI application entrypoint for AI Promotional Content Idea Generator."""

from io import BytesIO

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError

from app.config import settings
from app.schemas import (
    ContentIdeaData,
    ErrorResponse,
    GenerateContentSuccessResponse,
    HealthResponse,
    ResponseMeta,
)
from app.services.gemini_service import GeminiServiceError, generate_content_ideas


ALLOWED_IMAGE_MIME_TYPES = {
    "image/jpeg": "image/jpeg",
    "image/jpg": "image/jpeg",
    "image/png": "image/png",
    "image/webp": "image/webp",
    "image/gif": "image/gif",
}

app = FastAPI(
    title="AI Generate Ide Konten API",
    description=(
        "REST API untuk menghasilkan ide konten promosi dan caption otomatis berbasis gambar "
        "menggunakan Gemini Multimodal API. Dirancang agar mudah diintegrasikan oleh tim Backend/Full-stack."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(GeminiServiceError)
async def gemini_exception_handler(_: Request, exc: GeminiServiceError) -> JSONResponse:
    """Return consistent JSON error responses for AI service failures."""
    payload = ErrorResponse(
        error_code=exc.error_code,
        message=exc.message,
        detail=exc.detail,
    )
    return JSONResponse(status_code=exc.status_code, content=payload.model_dump())


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Return clear Indonesian validation errors for missing or invalid form fields."""
    payload = ErrorResponse(
        error_code="VALIDATION_ERROR",
        message="Input tidak valid atau ada field wajib yang belum diisi.",
        detail=str(exc.errors()),
    )
    return JSONResponse(status_code=422, content=payload.model_dump())


def _validate_image_file(file: UploadFile, content: bytes) -> str:
    """Validate uploaded file size, MIME type, and actual image integrity."""
    if not content:
        raise GeminiServiceError(
            message="File gambar tidak boleh kosong.",
            error_code="EMPTY_FILE",
            status_code=400,
        )

    if len(content) > settings.max_image_size_bytes:
        raise GeminiServiceError(
            message=f"Ukuran gambar melebihi batas maksimal {settings.max_image_size_mb} MB.",
            error_code="FILE_TOO_LARGE",
            status_code=400,
        )

    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_MIME_TYPES:
        raise GeminiServiceError(
            message="Format file tidak didukung. Gunakan gambar JPG, PNG, WEBP, atau GIF.",
            error_code="INVALID_FILE_TYPE",
            status_code=400,
            detail=f"content_type={content_type}",
        )

    try:
        with Image.open(BytesIO(content)) as img:
            img.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise GeminiServiceError(
            message="File yang diunggah bukan gambar yang valid atau rusak.",
            error_code="INVALID_IMAGE",
            status_code=400,
            detail=str(exc),
        ) from exc

    return ALLOWED_IMAGE_MIME_TYPES[content_type]


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"],
    summary="Cek status layanan API",
)
async def health_check() -> HealthResponse:
    """Health check endpoint for backend monitoring."""
    return HealthResponse(
        model=settings.gemini_model,
        api_key_configured=bool(settings.gemini_api_key),
    )


@app.post(
    "/api/v1/content-ideas/generate",
    response_model=GenerateContentSuccessResponse,
    responses={
        400: {"model": ErrorResponse, "description": "File gambar atau input tidak valid"},
        422: {"model": ErrorResponse, "description": "Field wajib belum diisi atau format salah"},
        429: {"model": ErrorResponse, "description": "Kuota Gemini API tercapai"},
        502: {"model": ErrorResponse, "description": "Gangguan layanan Gemini API"},
        504: {"model": ErrorResponse, "description": "Gemini API timeout"},
    },
    tags=["Content Ideas"],
    summary="Generate caption langsung dari gambar yang diunggah",
)
async def generate_content_endpoint(
    image: UploadFile = File(..., description="File gambar (JPG, PNG, WEBP, GIF, maks 10MB)"),
) -> GenerateContentSuccessResponse:
    """Accept an uploaded image and return a single ready-to-post caption."""
    image_bytes = await image.read()
    mime_type = _validate_image_file(image, image_bytes)

    ai_result = await generate_content_ideas(
        image_bytes=image_bytes,
        mime_type=mime_type,
    )

    caption = str(ai_result["caption"]).strip()
    return GenerateContentSuccessResponse(
        data=ContentIdeaData(caption=caption),
        meta=ResponseMeta(model=settings.gemini_model),
    )
