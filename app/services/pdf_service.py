import io
import os

import fitz
import pytesseract
from PIL import Image


# Update this path if Tesseract is installed somewhere else.
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def extract_text_from_pdf(pdf_path):
    """
    Extract text from a normal PDF.

    If a page contains little or no selectable text,
    convert that page to an image and run OCR.
    """

    extracted_pages = []

    try:
        document = fitz.open(pdf_path)

        for page_number, page in enumerate(document, start=1):
            page_text = page.get_text("text").strip()

            # Digital PDF page
            if len(page_text) >= 30:
                extracted_pages.append(
                    f"Page {page_number}:\n{page_text}"
                )
                continue

            # Scanned PDF page: render page as an image
            pixmap = page.get_pixmap(
                matrix=fitz.Matrix(2.5, 2.5),
                alpha=False
            )

            image_bytes = pixmap.tobytes("png")
            image = Image.open(io.BytesIO(image_bytes))

            ocr_text = pytesseract.image_to_string(
                image,
                lang="eng"
            ).strip()

            if ocr_text:
                extracted_pages.append(
                    f"Page {page_number}:\n{ocr_text}"
                )

        document.close()

        return "\n\n".join(extracted_pages).strip()

    except Exception as error:
        print(f"PDF extraction error: {error}")
        return ""