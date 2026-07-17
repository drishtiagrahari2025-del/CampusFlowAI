import os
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
from app.models.application import Application
from app.models.notification import Notification
from app.models.review import Review
from app.services.gemini_service import generate_application_summary
from app.services.pdf_service import extract_text_from_pdf
from app.student import student


ALLOWED_EXTENSIONS = {"pdf"}


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


def student_only():
    if current_user.role != "student":
        abort(403)


def get_student_notifications(limit=8):
    notifications = (
        Notification.query
        .filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .all()
    )

    unread_count = (
        Notification.query
        .filter_by(
            user_id=current_user.id,
            is_read=False
        )
        .count()
    )

    return notifications, unread_count


@student.route("/dashboard")
@login_required
def dashboard():
    student_only()

    applications = (
        Application.query
        .filter_by(student_id=current_user.id)
        .order_by(Application.submitted_at.desc())
        .all()
    )

    total_applications = len(applications)

    pending_count = sum(
        application.status == "Pending"
        for application in applications
    )

    approved_count = sum(
        application.status == "Approved"
        for application in applications
    )

    rejected_count = sum(
        application.status == "Rejected"
        for application in applications
    )

    notifications, unread_count = (
        get_student_notifications()
    )

    return render_template(
        "student/dashboard.html",
        applications=applications,
        total_applications=total_applications,
        pending_count=pending_count,
        approved_count=approved_count,
        rejected_count=rejected_count,
        notifications=notifications,
        unread_count=unread_count
    )


@student.route(
    "/application/new",
    methods=["GET", "POST"]
)
@login_required
def submit_application():
    student_only()

    if request.method == "POST":
        title = request.form.get(
            "title",
            ""
        ).strip()

        application_type = request.form.get(
            "application_type",
            ""
        ).strip()

        description = request.form.get(
            "description",
            ""
        ).strip()

        uploaded_file = request.files.get(
            "pdf_file"
        )

        if not title:
            flash(
                "Application title is required.",
                "danger"
            )
            return redirect(
                url_for("student.submit_application")
            )

        if not application_type:
            flash(
                "Please select an application type.",
                "danger"
            )
            return redirect(
                url_for("student.submit_application")
            )

        if not description:
            flash(
                "Application description is required.",
                "danger"
            )
            return redirect(
                url_for("student.submit_application")
            )

        saved_filename = None
        extracted_text = ""

        if uploaded_file and uploaded_file.filename:
            if not allowed_file(
                uploaded_file.filename
            ):
                flash(
                    "Only PDF files are allowed.",
                    "danger"
                )
                return redirect(
                    url_for("student.submit_application")
                )

            original_name = secure_filename(
                uploaded_file.filename
            )

            unique_name = (
                f"{current_user.id}_"
                f"{uuid4().hex}_"
                f"{original_name}"
            )

            upload_folder = current_app.config[
                "UPLOAD_FOLDER"
            ]

            os.makedirs(
                upload_folder,
                exist_ok=True
            )

            file_path = os.path.join(
                upload_folder,
                unique_name
            )

            uploaded_file.save(
                file_path
            )

            saved_filename = unique_name

            try:
                extracted_text = extract_text_from_pdf(
                    file_path
                )

                if extracted_text:
                    flash(
                        "PDF uploaded and text extracted successfully.",
                        "success"
                    )
                else:
                    flash(
                        "The PDF was uploaded, but no readable text "
                        "could be extracted.",
                        "warning"
                    )

            except Exception as error:
                print(
                    f"PDF extraction error: {error}"
                )

                extracted_text = ""

                flash(
                    "The PDF was uploaded, but text extraction failed.",
                    "warning"
                )

        ai_summary = None

        try:
            ai_summary = generate_application_summary(
                title=title,
                application_type=application_type,
                description=description,
                extracted_text=extracted_text,
                student_name=current_user.name,
                roll_number=(
                    current_user.roll_number
                    or "Not provided"
                ),
                registration_number=(
                    current_user.registration_number
                    or "Not provided"
                ),
                department=(
                    current_user.department
                    or "Not provided"
                ),
                program=(
                    current_user.program
                    or "Not provided"
                ),
                semester=(
                    str(current_user.semester)
                    if current_user.semester
                    else "Not provided"
                )
            )

        except Exception as error:
            print(
                f"Gemini summary error: {error}"
            )

            flash(
                "The application will be submitted, but the "
                "AI summary could not be generated.",
                "warning"
            )

        application = Application(
            title=title,
            application_type=application_type,
            description=description,
            pdf_file=saved_filename,
            extracted_text=extracted_text,
            ai_summary=ai_summary,
            status="Pending",
            current_stage="Junior Assistant",
            student_id=current_user.id
        )

        try:
            db.session.add(
                application
            )
            db.session.commit()

            flash(
                "Your application was submitted successfully.",
                "success"
            )

            return redirect(
                url_for("student.dashboard")
            )

        except Exception as error:
            db.session.rollback()

            print(
                f"Application submission error: {error}"
            )

            if saved_filename:
                saved_file_path = os.path.join(
                    current_app.config["UPLOAD_FOLDER"],
                    saved_filename
                )

                if os.path.exists(
                    saved_file_path
                ):
                    os.remove(
                        saved_file_path
                    )

            flash(
                "The application could not be submitted.",
                "danger"
            )

            return redirect(
                url_for("student.submit_application")
            )

    return render_template(
        "student/submit_application.html"
    )


@student.route(
    "/application/<int:application_id>"
)
@login_required
def application_details(application_id):
    student_only()

    application = Application.query.get_or_404(
        application_id
    )

    if application.student_id != current_user.id:
        abort(403)

    final_review = (
        Review.query
        .filter_by(
            application_id=application.id,
            reviewer_role="Director"
        )
        .order_by(Review.created_at.desc())
        .first()
    )

    notification = (
        Notification.query
        .filter_by(
            user_id=current_user.id,
            application_id=application.id,
            is_read=False
        )
        .order_by(Notification.created_at.desc())
        .first()
    )

    if notification:
        notification.is_read = True
        db.session.commit()

    notifications, unread_count = (
        get_student_notifications()
    )

    return render_template(
        "student/application_details.html",
        application=application,
        final_review=final_review,
        notifications=notifications,
        unread_count=unread_count
    )


@student.route(
    "/application/<int:application_id>/pdf"
)
@login_required
def view_pdf(application_id):
    student_only()

    application = Application.query.get_or_404(
        application_id
    )

    if application.student_id != current_user.id:
        abort(403)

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


@student.route(
    "/application/<int:application_id>/decision-document"
)
@login_required
def download_decision_document(application_id):
    student_only()

    application = Application.query.get_or_404(
        application_id
    )

    if application.student_id != current_user.id:
        abort(403)

    final_review = (
        Review.query
        .filter_by(
            application_id=application.id,
            reviewer_role="Director"
        )
        .order_by(Review.created_at.desc())
        .first_or_404()
    )

    if not final_review.student_document:
        abort(404)

    upload_folder = current_app.config[
        "UPLOAD_FOLDER"
    ]

    file_path = os.path.join(
        upload_folder,
        final_review.student_document
    )

    if not os.path.exists(file_path):
        abort(404)

    return send_from_directory(
        upload_folder,
        final_review.student_document,
        as_attachment=True
    )


@student.route(
    "/notifications/mark-all-read",
    methods=["POST"]
)
@login_required
def mark_all_notifications_read():
    student_only()

    (
        Notification.query
        .filter_by(
            user_id=current_user.id,
            is_read=False
        )
        .update(
            {"is_read": True},
            synchronize_session=False
        )
    )

    db.session.commit()

    flash(
        "Notifications marked as read.",
        "success"
    )

    return redirect(
        request.referrer
        or url_for("student.dashboard")
    )
