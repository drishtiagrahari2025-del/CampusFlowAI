from datetime import datetime
from app import db


class Application(db.Model):
    __tablename__ = "applications"

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(200), nullable=False)

    application_type = db.Column(db.String(100), nullable=False)

    description = db.Column(db.Text, nullable=False)

    pdf_file = db.Column(db.String(300))
    ocr_summary = db.Column(db.Text, nullable=True)
    extracted_text = db.Column(db.Text)
    ai_summary = db.Column(db.Text,nullable=True)

    status = db.Column(
        db.String(50),
        default="Pending"
    )

    current_stage = db.Column(
        db.String(100),
        default="Junior Assistant"
    )

    submitted_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id")
    )