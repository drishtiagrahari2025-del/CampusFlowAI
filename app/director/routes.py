import os
from datetime import datetime
from uuid import uuid4

from flask import (
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for
)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from app import db
from app.director import director
from app.models.application import Application
from app.models.notification import Notification
from app.models.review import Review
from app.services.gemini_service import (
    generate_application_summary,
    generate_previous_review_summary
)
from app.services.review_document_service import (
    extract_review_document_text
)


ALLOWED_REVIEW_EXTENSIONS = {
    "pdf",
    "doc",
    "docx",
    "jpg",
    "jpeg",
    "png"
}


def director_only():
    if current_user.role != "director":
        abort(403)


def allowed_review_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_REVIEW_EXTENSIONS
    )


def review_page(application_id):
    return url_for(
        "director.review_application",
        application_id=application_id
    )


def save_uploaded_document(
    uploaded_document,
    filename_prefix
):
    """
    Save an uploaded Director document and return its unique filename.
    """

    if not uploaded_document or not uploaded_document.filename:
        return None

    if not allowed_review_file(uploaded_document.filename):
        raise ValueError(
            "Documents must be PDF, DOC, DOCX, JPG, JPEG or PNG."
        )

    original_name = secure_filename(
        uploaded_document.filename
    )

    unique_name = (
        f"{filename_prefix}_{current_user.id}_"
        f"{uuid4().hex}_{original_name}"
    )

    upload_folder = current_app.config["UPLOAD_FOLDER"]

    os.makedirs(
        upload_folder,
        exist_ok=True
    )

    uploaded_document.save(
        os.path.join(
            upload_folder,
            unique_name
        )
    )

    return unique_name


@director.route("/dashboard")
@login_required
def dashboard():
    director_only()

    applications = (
        Application.query
        .filter_by(current_stage="Director")
        .order_by(Application.submitted_at.asc())
        .all()
    )

    pending_count = len(applications)

    approved_count = (
        Review.query
        .filter_by(
            reviewer_id=current_user.id,
            action="Approved"
        )
        .count()
    )

    rejected_count = (
        Review.query
        .filter_by(
            reviewer_id=current_user.id,
            action="Rejected"
        )
        .count()
    )

    return render_template(
        "director/dashboard.html",
        applications=applications,
        pending_count=pending_count,
        approved_count=approved_count,
        rejected_count=rejected_count
    )


@director.route(
    "/application/<int:application_id>",
    methods=["GET", "POST"]
)
@login_required
def review_application(application_id):
    director_only()

    application = Application.query.get_or_404(
        application_id
    )

    if application.current_stage != "Director":
        flash(
            "This application is no longer waiting for "
            "Director review.",
            "warning"
        )
        return redirect(
            url_for("director.dashboard")
        )

    if request.method == "POST":
        comment = request.form.get(
            "comment",
            ""
        ).strip()

        student_message = request.form.get(
            "student_message",
            ""
        ).strip()

        action = request.form.get(
            "action",
            ""
        ).strip()

        notify_student = (
            request.form.get("notify_student") == "yes"
        )

        internal_document = request.files.get(
            "supporting_document"
        )

        student_document = request.files.get(
            "student_document"
        )

        if not comment:
            flash(
                "Please enter final review comments.",
                "danger"
            )
            return redirect(
                review_page(application.id)
            )

        if not student_message:
            flash(
                "Please enter the message that will be sent "
                "to the student.",
                "danger"
            )
            return redirect(
                review_page(application.id)
            )

        if action not in {
            "approve",
            "reject"
        }:
            flash(
                "Invalid final decision.",
                "danger"
            )
            return redirect(
                review_page(application.id)
            )

        saved_internal_document = None
        saved_student_document = None

        try:
            saved_internal_document = save_uploaded_document(
                internal_document,
                "director_internal"
            )

            saved_student_document = save_uploaded_document(
                student_document,
                "director_student"
            )

        except ValueError as error:
            flash(
                str(error),
                "danger"
            )
            return redirect(
                review_page(application.id)
            )

        if action == "approve":
            review_action = "Approved"
            application.status = "Approved"
            notification_title = (
                "Application Approved"
            )
            notification_type = "success"
            success_message = (
                "Application approved and the student "
                "communication was saved."
            )

        else:
            review_action = "Rejected"
            application.status = "Rejected"
            notification_title = (
                "Application Rejected"
            )
            notification_type = "danger"
            success_message = (
                "Application rejected and the student "
                "communication was saved."
            )

        application.current_stage = "Completed"

        review = Review(
            application_id=application.id,
            reviewer_id=current_user.id,
            reviewer_role="Director",
            comment=comment,
            action=review_action,
            supporting_document=saved_internal_document,
            student_message=student_message,
            student_document=saved_student_document,
            notify_student=notify_student,
            decision_at=datetime.utcnow()
        )

        try:
            db.session.add(review)

            if notify_student:
                notification = Notification(
                    user_id=application.student_id,
                    application_id=application.id,
                    title=notification_title,
                    message=student_message,
                    notification_type=notification_type
                )
                db.session.add(notification)

            db.session.commit()

            flash(
                success_message,
                "success"
            )

            return redirect(
                url_for("director.dashboard")
            )

        except Exception as error:
            db.session.rollback()

            for filename in [
                saved_internal_document,
                saved_student_document
            ]:
                if filename:
                    file_path = os.path.join(
                        current_app.config["UPLOAD_FOLDER"],
                        filename
                    )

                    if os.path.exists(file_path):
                        os.remove(file_path)

            print(
                f"Director review error: {error}"
            )

            flash(
                "The final decision could not be saved. "
                "Please try again.",
                "danger"
            )

            return redirect(
                review_page(application.id)
            )

    pdf_uploaded = bool(
        application.pdf_file
    )

    ai_completed = bool(
        application.ai_summary
        and application.ai_summary.strip()
    )

    student_profile_complete = all([
        application.student.name,
        application.student.email,
        application.student.department
    ])

    dean_review_completed = any(
        review.reviewer_role == "Dean Academics"
        for review in application.reviews
    )

    completed_checks = sum([
        student_profile_complete,
        pdf_uploaded,
        ai_completed,
        dean_review_completed
    ])

    verification_percentage = int(
        (completed_checks / 4) * 100
    )

    return render_template(
        "director/review_application.html",
        application=application,
        pdf_uploaded=pdf_uploaded,
        ai_completed=ai_completed,
        student_profile_complete=student_profile_complete,
        dean_review_completed=dean_review_completed,
        verification_percentage=verification_percentage
    )


@director.route(
    "/application/<int:application_id>/generate-summary",
    methods=["POST"]
)
@login_required
def generate_summary(application_id):
    director_only()

    application = Application.query.get_or_404(
        application_id
    )

    if application.current_stage != "Director":
        flash(
            "This application is no longer available for "
            "Director review.",
            "warning"
        )
        return redirect(
            url_for("director.dashboard")
        )

    try:
        student_user = application.student

        application.ai_summary = generate_application_summary(
            title=application.title,
            application_type=application.application_type,
            description=application.description,
            extracted_text=application.extracted_text or "",
            student_name=student_user.name or "Not provided",
            roll_number=student_user.roll_number or "Not provided",
            registration_number=(
                student_user.registration_number
                or "Not provided"
            ),
            department=(
                student_user.department
                or "Not provided"
            ),
            program=(
                student_user.program
                or "Not provided"
            ),
            semester=(
                str(student_user.semester)
                if student_user.semester
                else "Not provided"
            )
        )

        db.session.commit()

        flash(
            "AI summary generated successfully.",
            "success"
        )

    except Exception as error:
        db.session.rollback()

        print(
            f"Director AI summary error: {error}"
        )

        flash(
            "The AI summary could not be generated. "
            "Check the terminal for details.",
            "danger"
        )

    return redirect(
        review_page(application.id)
    )


@director.route(
    "/application/<int:application_id>/summarize-previous-review",
    methods=["POST"]
)
@login_required
def summarize_previous_review(application_id):
    director_only()

    application = Application.query.get_or_404(
        application_id
    )

    if application.current_stage != "Director":
        flash(
            "This application is no longer available for "
            "Director review.",
            "warning"
        )
        return redirect(
            url_for("director.dashboard")
        )

    previous_review = (
        Review.query
        .filter_by(
            application_id=application.id,
            reviewer_role="Dean Academics"
        )
        .order_by(Review.created_at.desc())
        .first()
    )

    if not previous_review:
        flash(
            "No Dean Academics review was found.",
            "warning"
        )
        return redirect(
            review_page(application.id)
        )

    try:
        document_text = extract_review_document_text(
            current_app.config["UPLOAD_FOLDER"],
            previous_review.supporting_document
        )

        previous_review.ai_summary = (
            generate_previous_review_summary(
                reviewer_role=previous_review.reviewer_role,
                review_comment=previous_review.comment,
                supporting_document_text=document_text
            )
        )

        db.session.commit()

        flash(
            "Dean Academics handoff summarized successfully.",
            "success"
        )

    except Exception as error:
        db.session.rollback()

        print(
            f"Director handoff-summary error: {error}"
        )

        flash(
            "The Dean Academics handoff could not be summarized. "
            "Check the terminal for details.",
            "danger"
        )

    return redirect(
        review_page(application.id)
    )


@director.route(
    "/application/<int:application_id>/pdf"
)
@login_required
def view_pdf(application_id):
    director_only()

    application = Application.query.get_or_404(
        application_id
    )

    if not application.pdf_file:
        abort(404)

    upload_folder = current_app.config[
        "UPLOAD_FOLDER"
    ]

    file_path = os.path.join(
        upload_folder,
        application.pdf_file
    )

    if not os.path.exists(file_path):
        abort(404)

    return send_from_directory(
        upload_folder,
        application.pdf_file,
        as_attachment=False
    )


@director.route(
    "/review/<int:review_id>/document"
)
@login_required
def view_review_document(review_id):
    director_only()

    review = Review.query.get_or_404(
        review_id
    )

    if not review.supporting_document:
        abort(404)

    upload_folder = current_app.config[
        "UPLOAD_FOLDER"
    ]

    file_path = os.path.join(
        upload_folder,
        review.supporting_document
    )

    if not os.path.exists(file_path):
        abort(404)

    return send_from_directory(
        upload_folder,
        review.supporting_document,
        as_attachment=False
    )
