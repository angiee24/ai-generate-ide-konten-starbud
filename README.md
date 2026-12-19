# AI Generate Ide Konten API

REST API berbasis **FastAPI** dan **Gemini Multimodal (`gemini-3.5-flash-lite`)** untuk membantu pemilik usaha menghasilkan ide konten promosi dan caption otomatis dari gambar produk yang diunggah.

## Fitur Utama

- **Upload Gambar + Brief Promosi (`multipart/form-data`)**: Menerima gambar produk/promosi (JPG, PNG, WEBP, GIF) beserta topik/tujuan promosi, target audiens, jenis konten, gaya bahasa, dan jumlah ide.
- **Output Terstruktur (JSON)**: Menghasilkan analisis singkat gambar, judul konsep, alur/konsep visual, *hook*, caption siap pakai, *call to action* (CTA), dan hashtag.
- **Siap Integrasi Backend / Full-stack**:
  - Dokumentasi interaktif **Swagger UI** di `/docs` dan **ReDoc** di `/redoc`.
  - Kontrak response & kode error yang konsisten (`400`, `422`, `429`, `502`, `504`).
  - CORS aktif untuk memudahkan integrasi lintas domain/port.

---

## Cara Menjalankan Server

1. **Siapkan environment variable** (`.env` sudah terkonfigurasi, atau salin dari `.env.example`):
   ```bash
   cp .env.example .env
   ```
2. **Install dependensi** (jika belum terpasang):
   ```bash
   pip install -r requirements.txt
   ```
3. **Jalankan server FastAPI**:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
4. **Buka Dokumentasi Interaktif (Swagger UI)**:
   - Swagger UI: `http://localhost:8000/docs`
   - Health Check: `http://localhost:8000/health`

---

## Kontrak API (Untuk Tim Backend / Full-stack)

### 1. Health Check
- **Endpoint**: `GET /health`
- **Response `200 OK`**:
  ```json
  {
    "status": "ok",
    "service": "ai-generate-ide-konten",
    "model": "gemini-3.5-flash-lite",
    "api_key_configured": true
  }
  ```

### 2. Generate Ide Konten & Caption
- **Endpoint**: `POST /api/v1/content-ideas/generate`
- **Content-Type**: `multipart/form-data`

#### Request Fields
| Field | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `image` | File | Ya | Gambar produk/konten (`image/jpeg`, `image/png`, `image/webp`, `image/gif`, maks 10 MB) |

#### Contoh Request (`curl`)
```bash
curl -X POST "http://localhost:8000/api/v1/content-ideas/generate" \
  -F "image=@produk.jpg"
```

#### Response Sukses (`200 OK`)
```json
{
  "success": true,
  "message": "Berhasil menghasilkan caption.",
  "data": {
    "caption": "Saatnya recharge energi dengan segelas es kopi susu favoritmu! #kopisusu #ngopi"
  },
  "meta": {
    "model": "gemini-3.5-flash-lite"
  }
}
```

#### Format & Kode Error
Semua error mengembalikan struktur JSON yang seragam:
```json
{
  "success": false,
  "error_code": "INVALID_FILE_TYPE",
  "message": "Format file tidak didukung. Gunakan gambar JPG, PNG, WEBP, atau GIF.",
  "detail": "..."
}
```

| HTTP Status | `error_code` | Penyebab |
|---|---|---|
| `400` | `EMPTY_FILE`, `FILE_TOO_LARGE`, `INVALID_FILE_TYPE`, `INVALID_IMAGE`, `IRRELEVANT_IMAGE`, `EMPTY_REQUIRED_FIELD` | File gambar tidak valid/terlalu besar, gambar tidak berkaitan dengan topik/brand promosi, atau field wajib kosong |
| `422` | `VALIDATION_ERROR` | Field wajib tidak dikirim atau tipe parameter salah |
| `429` | `RATE_LIMIT_EXCEEDED` | Kuota / batas rate Gemini API tercapai |
| `502` | `AI_AUTH_ERROR`, `AI_CONNECTION_ERROR`, `AI_SERVICE_ERROR`, `AI_INVALID_RESPONSE` | Gangguan koneksi, autentikasi, atau respons dari Gemini API |
| `504` | `AI_TIMEOUT` | Gemini API melebihi batas waktu tunggu (`GEMINI_TIMEOUT_SECONDS`) |
