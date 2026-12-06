# Troubleshooting Guide
- **PostgreSQL unavailable**: System automatically falls back to `data/propertyops.db` (SQLite). Check `GET /api/v1/system/health` to verify active backend.
- **Tesseract OCR missing**: PDFs use PyPDF/PyMuPDF; PNG/JPG images use Pillow verification + metadata fallback. Install Tesseract-OCR for full raster OCR.
- **n8n offline**: `scripts/run_scheduler.py` provides APScheduler fallback for daily sweeps.
- **401/403 API errors**: Ensure JWT Bearer token is present and user role has permission (`ADMIN` required for Settings updates).
