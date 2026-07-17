from datetime import datetime

from app import db


class Review(db.Model):
    __tablename__ = "reviews"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    application_id = db.Column(
        db.Integer,
        db.ForeignKey("applications.id"),
        nullable=False
    )

    reviewer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    reviewer_role = db.Column(
        db.String(50),
        nullable=False
    )

    comment = db.Column(
        db.Text,
        nullable=False
    )

    action = db.Column(
        db.String(50),
        nullable=False
    )

    supporting_document = db.Column(
        db.String(300),
        nullable=True
    )

    ai_summary = db.Column(
        db.Text,
        nullable=True
    )

    # Message shown to the student after the Director's decision
    student_message = db.Column(
        db.Text,
        nullable=True
    )

    # Official approval/rejection document for the student
    student_document = db.Column(
        db.String(300),
        nullable=True
    )

    # Whether a student notification should be created
    notify_student = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    # Final decision timestamp
    decision_at = db.Column(
        db.DateTime,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    application = db.relationship(
        "Application",
        backref=db.backref(
            "reviews",
            lazy=True,
            cascade="all, delete-orphan"
        )
    )

    reviewer = db.relationship(
        "User",
        backref="submitted_reviews"
    )

    def __repr__(self):
        return (
            f"<Review {self.id} "
            f"{self.reviewer_role} "
            f"{self.action}>"
        )