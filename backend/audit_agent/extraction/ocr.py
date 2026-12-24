import platform
from functools import lru_cache
from pathlib import Path
import pytesseract
from PIL import Image

OCR_UNAVAILABLE_MESSAGE = (
    "OCR is unavailable on this deployment, so photos and scanned files cannot be read. "
    "Upload a PDF that contains selectable text instead."
)


class OcrUnavailable(RuntimeError):
    """The Tesseract program is not installed here. Text PDFs still work (they need no OCR)."""

    def __init__(self, message: str = OCR_UNAVAILABLE_MESSAGE):
        super().__init__(message)


@lru_cache(maxsize=1)
def ocr_available() -> bool:
    """Is the Tesseract program installed and runnable? Checked once per process."""
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:  # noqa: BLE001 - not installed, not executable, or broken: all mean "cannot OCR"
        return False


def _ocr(image) -> str:
    try:
        return pytesseract.image_to_string(image)
    except pytesseract.TesseractNotFoundError as error:
        raise OcrUnavailable() from error


# Set Tesseract path only on Windows — on Linux (Streamlit Cloud) it's in PATH
if platform.system() == "Windows":
    _win_path = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if _win_path.exists():
        pytesseract.pytesseract.tesseract_cmd = str(_win_path)


def _extract_text_from_pdf(path: Path) -> str:
    try:
        import fitz
    except ImportError as error:
        raise RuntimeError(
            "PDF support requires PyMuPDF. Install project requirements and try again."
        ) from error

    with fitz.open(str(path)) as document:
        page_text = []

        for page in document:
            text = page.get_text("text").strip()
            if text:
                page_text.append(text)

        if page_text:
            return "\n\n".join(page_text).strip()

        ocr_text = []
        matrix = fitz.Matrix(2, 2)

        for page in document:
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            image = Image.frombytes(
                "RGB",
                [pixmap.width, pixmap.height],
                pixmap.samples,
            )
            text = _ocr(image).strip()
            if text:
                ocr_text.append(text)

    return "\n\n".join(ocr_text).strip()


def extract_text_from_image(image_path: str) -> str:
    path = Path(image_path)

    if not path.exists():
        raise FileNotFoundError(f"Invoice file not found: {image_path}")

    if path.suffix.lower() == ".pdf":
        return _extract_text_from_pdf(path)

    image = Image.open(path)
    text = _ocr(image)

    return text.strip()


def extract_text_from_file(file_path: str) -> str:
    return extract_text_from_image(file_path)
