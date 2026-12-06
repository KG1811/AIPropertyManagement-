"""Document text extraction (PyPDF / PyMuPDF) and image OCR (Tesseract + Pillow fallback)."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Tuple

from PIL import Image, PngImagePlugin
from pypdf import PdfReader

from backend.config import settings

logger = logging.getLogger(__name__)


def _find_tesseract_cmd() -> str | None:
    if settings.tesseract_cmd and Path(settings.tesseract_cmd).exists():
        return settings.tesseract_cmd
    which = shutil.which("tesseract")
    if which:
        return which
    win_default = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if win_default.exists():
        return str(win_default)
    return None


def extract_text_from_document(file_path: str | Path) -> Tuple[str, str]:
    """Extract text from PDF, PNG, or JPG files.

    Returns (extracted_text, extraction_method).
    """
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext == ".pdf":
        text_parts: list[str] = []
        try:
            reader = PdfReader(str(path))
            for page in reader.pages:
                page_txt = page.extract_text() or ""
                if page_txt.strip():
                    text_parts.append(page_txt.strip())
        except Exception as exc:
            logger.warning("PyPDF extraction failed for %s: %s", path.name, exc)

        if not text_parts:
            try:
                import fitz  # PyMuPDF

                with fitz.open(str(path)) as doc:
                    for page in doc:
                        txt = page.get_text("text") or ""
                        if txt.strip():
                            text_parts.append(txt.strip())
            except Exception as exc:
                logger.warning("PyMuPDF fallback failed for %s: %s", path.name, exc)

        return "\n".join(text_parts).strip(), "pypdf"

    if ext in {".png", ".jpg", ".jpeg"}:
        # 1. Try Tesseract OCR if binary is installed
        tess_cmd = _find_tesseract_cmd()
        if tess_cmd:
            try:
                import pytesseract

                pytesseract.pytesseract.tesseract_cmd = tess_cmd
                with Image.open(path) as img:
                    ocr_txt = pytesseract.image_to_string(img) or ""
                    if ocr_txt.strip():
                        return ocr_txt.strip(), "tesseract_ocr"
            except Exception as exc:
                logger.warning("Tesseract OCR failed for %s: %s", path.name, exc)

        # 2. Fallback: inspect Pillow image info/metadata (useful when Tesseract binary is absent in local dev)
        try:
            with Image.open(path) as img:
                img.verify()
            with Image.open(path) as img:
                info_chunks = []
                for key in ("ocr_text", "Description", "Comment", "Title"):
                    val = img.info.get(key)
                    if isinstance(val, str) and val.strip():
                        info_chunks.append(val.strip())
                exif = img.getexif()
                if exif:
                    # 270 = ImageDescription
                    desc = exif.get(270)
                    if isinstance(desc, str) and desc.strip():
                        info_chunks.append(desc.strip())
                if info_chunks:
                    return "\n".join(info_chunks), "image_metadata_fallback"
                return (
                    f"[Image validated: {path.name}, format={img.format}, size={img.size[0]}x{img.size[1]}. "
                    f"Install Tesseract-OCR binary for full raster OCR.]",
                    "pillow_verified_no_ocr_binary",
                )
        except Exception as exc:
            logger.warning("Image processing failed for %s: %s", path.name, exc)
            return "", "unreadable_image"

    return "", "unsupported_format"
