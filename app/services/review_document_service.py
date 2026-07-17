import os

from app.services.pdf_service import extract_text_from_pdf


def extract_review_document_text(
    upload_folder,
    filename,
):
    """
    Extract readable text from a previous review attachment.

    PDF files are supported for AI summarization.
    Other file types remain available for manual viewing.
    """

    if not filename:
        return ""

    file_path = os.path.join(
        upload_folder,
        filename,
    )

    if not os.path.exists(file_path):
        return ""

    extension = (
        filename.rsplit(".", 1)[1].lower()
        if "." in filename
        else ""
    )

    if extension == "pdf":
        return extract_text_from_pdf(
            file_path
        )

    return (
        "The previous reviewer uploaded a non-PDF document. "
        "Its contents must be checked manually."
    )