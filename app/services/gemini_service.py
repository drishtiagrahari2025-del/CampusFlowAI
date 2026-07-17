import os
import re
from html import escape
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


# ---------------------------------------------------------
# Environment configuration
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(
    dotenv_path=ENV_FILE,
    override=True,
)

MODEL_NAME = "gemini-2.5-flash"


def clean_value(value, fallback="Not provided"):
    """
    Convert an optional value into clean text.
    """

    if value is None:
        return fallback

    cleaned_value = str(value).strip()

    if not cleaned_value:
        return fallback

    return cleaned_value


def format_summary_as_html(summary):
    """
    Format the Gemini plain-text response as safe HTML.

    This function:
    - keeps the summary content unchanged;
    - makes section headings bold;
    - makes every label before a colon bold;
    - preserves all line breaks;
    - escapes any unexpected HTML returned by Gemini.
    """

    # Escape Gemini output before inserting our own HTML tags.
    formatted_summary = escape(
        summary.strip()
    )

    # -----------------------------------------------------
    # Bold the major section headings
    # -----------------------------------------------------

    headings = [
        "APPLICATION REQUEST",
        "SUPPORTING PDF FINDINGS",
        "VERIFICATION",
        "RECOMMENDATION",
        "CAUTION",
        "PREVIOUS REVIEW SUMMARY",
"SUPPORTING DOCUMENT",
"NEXT REVIEW POINT",
    ]

    for heading in headings:
        formatted_summary = re.sub(
            rf"(?m)^{re.escape(heading)}$",
            f"<strong>{heading}</strong>",
            formatted_summary,
        )

    # -----------------------------------------------------
    # Automatically bold every label before a colon
    # -----------------------------------------------------
    #
    # Examples:
    #
    # Document type: Medical Certificate
    # Name match: Yes
    # Evidence strength: Partial
    #
    # become:
    #
    # <strong>Document type:</strong> Medical Certificate
    # <strong>Name match:</strong> Yes
    # <strong>Evidence strength:</strong> Partial
    #
    # It also works when the line begins with a bullet:
    #
    # - Diagnosis: Acute Viral Fever
    # -----------------------------------------------------

    formatted_summary = re.sub(
        r"(?m)^(\s*-\s*)?([^:\n]{2,80}):",
        lambda match: (
            f"{match.group(1) or ''}"
            f"<strong>{match.group(2).strip()}:</strong>"
        ),
        formatted_summary,
    )

    return formatted_summary


def generate_application_summary(
    title,
    application_type,
    description,
    extracted_text="",
    student_name="Not provided",
    roll_number="Not provided",
    registration_number="Not provided",
    department="Not provided",
    program="Not provided",
    semester="Not provided",
):
    """
    Generate one concise administrative summary using:

    1. Student profile details.
    2. The student's written application.
    3. OCR text from the supporting PDF.
    """

    # -----------------------------------------------------
    # Validate Gemini API key
    # -----------------------------------------------------

    api_key = os.environ.get(
        "GEMINI_API_KEY",
        "",
    ).strip()

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. "
            f"Expected .env file at: {ENV_FILE}"
        )

    # -----------------------------------------------------
    # Clean application data
    # -----------------------------------------------------

    title = clean_value(title)
    application_type = clean_value(application_type)
    student_name = clean_value(student_name)
    roll_number = clean_value(roll_number)

    registration_number = clean_value(
        registration_number
    )

    department = clean_value(department)
    program = clean_value(program)
    semester = clean_value(semester)

    typed_application = clean_value(
        description,
        "No written application was provided.",
    )[:12000]

    supporting_document_text = clean_value(
        extracted_text,
        "No readable text was extracted from the uploaded PDF.",
    )[:35000]

    # -----------------------------------------------------
    # Gemini client
    # -----------------------------------------------------

    client = genai.Client(
        api_key=api_key
    )

    # -----------------------------------------------------
    # Summary prompt
    # -----------------------------------------------------

    prompt = f"""
You are a university administrative review assistant.

Analyse both:

1. The student's written application.
2. The OCR-extracted text from the supporting PDF.

Your response must be concise, factual and useful to a university
administrative reviewer.

Do not copy complete sentences from the student's application.
Do not simply rewrite the application letter.
Do not repeat the same information.
Do not invent information.
Do not claim that the supporting document is genuine or authentic.
Return plain text only.
Do not use Markdown symbols such as **, # or backticks.

Keep the complete response between 150 and 220 words.

You must include every required section.
Complete the entire response before stopping.
Never end in the middle of a word, sentence, bullet point or section.

STUDENT DETAILS

Name: {student_name}
Roll number: {roll_number}
Registration number: {registration_number}
Department: {department}
Program: {program}
Semester: {semester}

APPLICATION DETAILS

Title: {title}
Application type: {application_type}

STUDENT'S WRITTEN APPLICATION

--- BEGIN APPLICATION ---

{typed_application}

--- END APPLICATION ---

SUPPORTING PDF OCR TEXT

--- BEGIN PDF OCR ---

{supporting_document_text}

--- END PDF OCR ---

Return exactly this structure:

APPLICATION REQUEST

Write one or two concise sentences explaining the student's request.

SUPPORTING PDF FINDINGS

Give exactly five concise bullet points beginning with "- ".

Prioritise the most important available information from the PDF,
including:

- document type,
- person named,
- hospital or issuing institution,
- examination or issue date,
- diagnosis or stated reason,
- treatment,
- medical advice,
- rest period,
- fitness or return date,
- doctor information,
- certificate information,
- attendance details,
- and document disclaimers.

VERIFICATION

Name match: Yes, No or Unclear
Reason match: Yes, No or Unclear
Date match: Yes, No or Unclear
Evidence strength: Strong, Partial or Insufficient
OCR quality: High, Medium or Low

RECOMMENDATION

Choose exactly one:

Forward for further review
Request additional information
Request a clearer supporting document
Manual verification required

Then give one concise sentence explaining why.

CAUTION

AI-generated review. Verify all details against the original
application, supporting PDF and institutional rules.
"""

    # -----------------------------------------------------
    # Generate the Gemini response
    # -----------------------------------------------------

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.0,
            max_output_tokens=1600,
            thinking_config=types.ThinkingConfig(
                thinking_budget=0
            ),
        ),
    )

    finish_reason = None

    if response.candidates:
        finish_reason = (
            response.candidates[0].finish_reason
        )

    print(
        "Gemini finish reason:",
        finish_reason,
    )

    summary = getattr(
        response,
        "text",
        None,
    )

    if not summary or not summary.strip():
        raise RuntimeError(
            "Gemini returned an empty review."
        )

    # Convert only the headings and labels to bold HTML.
    return format_summary_as_html(summary)
def generate_previous_review_summary(
    reviewer_role,
    review_comment,
    supporting_document_text="",
):
    """
    Generate a concise summary of the previous officer's review
    and uploaded supporting document.
    """

    api_key = os.environ.get(
        "GEMINI_API_KEY",
        "",
    ).strip()

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing."
        )

    reviewer_role = clean_value(
        reviewer_role,
        "Previous reviewer",
    )

    review_comment = clean_value(
        review_comment,
        "No review comment was provided.",
    )[:10000]

    supporting_document_text = clean_value(
        supporting_document_text,
        "No readable supporting-document text was available.",
    )[:25000]

    client = genai.Client(
        api_key=api_key
    )

    prompt = f"""
You are a university administrative review assistant.

Summarize the previous officer's review comment and supporting
document for the next decision-maker.

Previous reviewer:
{reviewer_role}

Previous review comment:

--- BEGIN REVIEW COMMENT ---

{review_comment}

--- END REVIEW COMMENT ---

Text extracted from the previous reviewer's supporting document:

--- BEGIN SUPPORTING DOCUMENT ---

{supporting_document_text}

--- END SUPPORTING DOCUMENT ---

Requirements:

- Keep the full response between 70 and 120 words.
- Be concise, factual and professional.
- Do not copy long sentences.
- Do not invent information.
- Clearly separate the reviewer's observations from the document.
- Mention important rules, dates, deficiencies or recommendations.
- Do not claim that a document is authentic.
- Return plain text only.
- Do not use Markdown.

Return exactly this structure:

PREVIOUS REVIEW SUMMARY

Write two or three concise sentences covering the officer's main
observations.

SUPPORTING DOCUMENT

Write one or two concise sentences explaining the most relevant rule,
evidence or information found in the uploaded document.

NEXT REVIEW POINT

Write one concise sentence stating what the current reviewer should
verify or consider.
"""

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.0,
            max_output_tokens=900,
            thinking_config=types.ThinkingConfig(
                thinking_budget=0
            ),
        ),
    )

    summary = getattr(
        response,
        "text",
        None,
    )

    if not summary or not summary.strip():
        raise RuntimeError(
            "Gemini returned an empty previous-review summary."
        )

    return format_summary_as_html(
        summary
    )