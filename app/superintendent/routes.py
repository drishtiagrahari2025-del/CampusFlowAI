import os
from uuid import uuid4

from flask import (
    render_template,
    redirect,
    url_for,
    flash,
    request,
    current_app,
    send_from_directory,
    abort,
)
from flask_login import (
    login_required,
    current_user,
)
from werkzeug.utils import secure_filename

from app import db
from app.superintendent import superintendent
from app.models.application import Application
from app.models.review import Review
from app.models.notification import Notification
from app.services.gemini_service import (
    generate_application_summary,
)
from app.services.gemini_service import (
    generate_application_summary,
    generate_previous_review_summary,
)

from app.services.review_document_service import (
    extract_review_document_text,
)

ALLOWED_REVIEW_EXTENSIONS = {
    "pdf",
    "doc",
    "docx",
    "jpg",
    "jpeg",
    "png",
}


def superintendent_only():
    """
    Allow access only to Superintendent users.
    """

    if current_user.role != "superintendent":
        abort(403)


def allowed_review_file(filename):
    """
    Check whether a Superintendent attachment is allowed.
    """

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_REVIEW_EXTENSIONS
    )


def review_page(application_id):
    """
    Return the Superintendent review-page URL.
    """

    return url_for(
        "superintendent.review_application",
        application_id=application_id,
    )


@superintendent.route("/dashboard")
@login_required
def dashboard():
    superintendent_only()

    applications = (
        Application.query
        .filter_by(current_stage="Superintendent")
        .order_by(Application.submitted_at.asc())
        .all()
    )

    pending_count = len(applications)

    forwarded_count = (
        Review.query
        .filter_by(
            reviewer_id=current_user.id,
            action="Forwarded",
        )
        .count()
    )

    rejected_count = (
        Review.query
        .filter_by(
            reviewer_id=current_user.id,
            action="Rejected",
        )
        .count()
    )

    return render_template(
        "superintendent/dashboard.html",
        applications=applications,
        pending_count=pending_count,
        forwarded_count=forwarded_count,
        rejected_count=rejected_count,
    )

@superintendent.route(
    "/application/<int:application_id>",
    methods=["GET", "POST"],
)
@login_required
def review_application(application_id):
    superintendent_only()

    application = Application.query.get_or_404(
        application_id
    )

    if application.current_stage != "Superintendent":
        flash(
            "This application is no longer waiting for "
            "Superintendent review.",
            "warning",
        )

        return redirect(
            url_for("superintendent.dashboard")
        )

    if request.method == "POST":

        comment = request.form.get(
            "comment",
            "",
        ).strip()

        action = request.form.get(
            "action",
            "",
        ).strip()

        student_message = request.form.get(
            "student_message",
            "",
        ).strip()

        uploaded_document = request.files.get(
            "supporting_document"
        )

        if not comment:
            flash(
                "Please enter a review comment.",
                "danger",
            )

            return redirect(
                review_page(application.id)
            )

        if action not in {
            "forward",
            "reject",
        }:
            flash(
                "Invalid review action.",
                "danger",
            )

            return redirect(
                review_page(application.id)
            )

        if action == "reject" and not student_message:
            flash(
                "Please enter a message for the student before rejecting "
                "the application.",
                "danger",
            )

            return redirect(
                review_page(application.id)
            )

        saved_document_name = None

        if uploaded_document and uploaded_document.filename:

            if not allowed_review_file(
                uploaded_document.filename
            ):
                flash(
                    "Supporting documents must be PDF, DOC, "
                    "DOCX, JPG, JPEG or PNG.",
                    "danger",
                )

                return redirect(
                    review_page(application.id)
                )

            original_name = secure_filename(
                uploaded_document.filename
            )

            saved_document_name = (
                f"superintendent_{current_user.id}_"
                f"{uuid4().hex}_{original_name}"
            )

            upload_folder = current_app.config[
                "UPLOAD_FOLDER"
            ]

            os.makedirs(
                upload_folder,
                exist_ok=True,
            )

            document_path = os.path.join(
                upload_folder,
                saved_document_name,
            )

            uploaded_document.save(
                document_path
            )

        if action == "forward":

            review_action = "Forwarded"
            application.current_stage = "Dean Academics"
            application.status = "Pending"

            success_message = (
                "Application forwarded to the Dean Academics."
            )

        else:

            review_action = "Rejected"
            application.current_stage = "Completed"
            application.status = "Rejected"

            success_message = (
                "Application rejected successfully."
            )

        review = Review(
            application_id=application.id,
            reviewer_id=current_user.id,
            reviewer_role="Superintendent",
            comment=comment,
            action=review_action,
            supporting_document=saved_document_name,
            student_message=(
                student_message if action == "reject" else None
            ),
        )

        rejection_notification = None

        if action == "reject":
            rejection_notification = Notification(
                user_id=application.student_id,
                application_id=application.id,
                title="Application Rejected",
                message=(
                    "Your application was rejected by the Superintendent. "
                    "Open the application to view the reason."
                ),
                notification_type="danger",
                is_read=False,
            )

        try:
            db.session.add(review)

            if rejection_notification:
                db.session.add(rejection_notification)
            db.session.commit()

            flash(
                success_message,
                "success",
            )

            return redirect(
                url_for("superintendent.dashboard")
            )

        except Exception as error:
            db.session.rollback()

            if saved_document_name:

                document_path = os.path.join(
                    current_app.config[
                        "UPLOAD_FOLDER"
                    ],
                    saved_document_name,
                )

                if os.path.exists(document_path):
                    os.remove(document_path)

            print(
                f"Superintendent review error: {error}"
            )

            flash(
                "The review could not be saved. "
                "Please try again.",
                "danger",
            )

            return redirect(
                review_page(application.id)
            )

    pdf_uploaded = bool(
        application.pdf_file
    )

    ocr_completed = bool(
        application.extracted_text
        and application.extracted_text.strip()
    )

    ai_completed = bool(
        application.ai_summary
        and application.ai_summary.strip()
    )

    student_profile_complete = all([
        application.student.name,
        application.student.email,
        application.student.department,
    ])

    junior_review_completed = any(
        review.reviewer_role == "Junior Assistant"
        for review in application.reviews
    )

    superintendent_review_started = any(
        review.reviewer_role == "Superintendent"
        for review in application.reviews
    )

    completed_checks = sum([
        student_profile_complete,
        pdf_uploaded,
        ocr_completed,
        ai_completed,
        junior_review_completed,
    ])

    verification_percentage = int(
        (completed_checks / 5) * 100
    )

    return render_template(
        "superintendent/review_application.html",
        application=application,
        pdf_uploaded=pdf_uploaded,
        ocr_completed=ocr_completed,
        ai_completed=ai_completed,
        student_profile_complete=student_profile_complete,
        junior_review_completed=junior_review_completed,
        superintendent_review_started=(
            superintendent_review_started
        ),
        verification_percentage=verification_percentage,
    )


@superintendent.route(
    "/application/<int:application_id>/generate-summary",
    methods=["POST"],
)
@login_required
def generate_summary(application_id):
    superintendent_only()

    application = Application.query.get_or_404(
        application_id
    )

    if application.current_stage != "Superintendent":
        flash(
            "This application is no longer available for "
            "Superintendent review.",
            "warning",
        )

        return redirect(
            url_for("superintendent.dashboard")
        )

    try:
        student_user = application.student

        summary = generate_application_summary(
            title=application.title,
            application_type=(
                application.application_type
            ),
            description=application.description,
            extracted_text=(
                application.extracted_text or ""
            ),
            student_name=(
                student_user.name or "Not provided"
            ),
            roll_number=(
                student_user.roll_number or "Not provided"
            ),
            registration_number=(
                student_user.registration_number
                or "Not provided"
            ),
            department=(
                student_user.department or "Not provided"
            ),
            program=(
                student_user.program or "Not provided"
            ),
            semester=(
                str(student_user.semester)
                if student_user.semester
                else "Not provided"
            ),
        )

        application.ai_summary = summary
        db.session.commit()

        flash(
            "AI summary generated successfully.",
            "success",
        )

    except Exception as error:
        db.session.rollback()

        print(
            f"Superintendent AI summary error: {error}"
        )

        error_text = str(error)

        if "getaddrinfo failed" in error_text:
            message = (
                "Gemini could not be reached. Check your "
                "internet connection, DNS, VPN or firewall."
            )

        elif "GEMINI_API_KEY" in error_text:
            message = (
                "The Gemini API key is missing or "
                "could not be loaded."
            )

        else:
            message = (
                "The AI summary could not be generated. "
                "Check the terminal for details."
            )

        flash(
            message,
            "danger",
        )

    return redirect(
        review_page(application.id)
    )


@superintendent.route(
    "/application/<int:application_id>/pdf"
)
@login_required
def view_pdf(application_id):
    superintendent_only()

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
        application.pdf_file,
    )

    if not os.path.exists(file_path):
        abort(404)

    return send_from_directory(
        upload_folder,
        application.pdf_file,
        as_attachment=False,
    )


@superintendent.route(
    "/review/<int:review_id>/document"
)
@login_required
def view_review_document(review_id):
    superintendent_only()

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
        review.supporting_document,
    )

    if not os.path.exists(file_path):
        abort(404)

    return send_from_directory(
        upload_folder,
        review.supporting_document,
        as_attachment=False,
    )
@superintendent.route(
    "/application/<int:application_id>/summarize-previous-review",
    methods=["POST"],
)
@login_required
def summarize_previous_review(application_id):
    superintendent_only()

    application = Application.query.get_or_404(
        application_id
    )

    if application.current_stage != "Superintendent":
        flash(
            "This application is no longer available for "
            "Superintendent review.",
            "warning",
        )
        return redirect(
            url_for("superintendent.dashboard")
        )

    previous_review = (
        Review.query
        .filter_by(
            application_id=application.id,
            reviewer_role="Junior Assistant",
        )
        .order_by(Review.created_at.desc())
        .first()
    )

    if not previous_review:
        flash(
            "No Junior Assistant review was found.",
            "warning",
        )
        return redirect(
            review_page(application.id)
        )

    try:
        document_text = extract_review_document_text(
            current_app.config["UPLOAD_FOLDER"],
            previous_review.supporting_document,
        )

        previous_review.ai_summary = (
            generate_previous_review_summary(
                reviewer_role=previous_review.reviewer_role,
                review_comment=previous_review.comment,
                supporting_document_text=document_text,
            )
        )

        db.session.commit()

        flash(
            "Junior Assistant review summarized successfully.",
            "success",
        )

    except Exception as error:
        db.session.rollback()

        print(
            f"Previous-review summary error: {error}"
        )

        flash(
            "The previous review could not be summarized. "
            "Check the terminal for details.",
            "danger",
        )

    return redirect(
        review_page(application.id)
    )