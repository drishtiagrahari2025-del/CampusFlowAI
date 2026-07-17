import os
from uuid import uuid4

from flask import (
    render_template,
    redirect,
    url_for,
    flash,
    current_app
)

from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user
)

from werkzeug.utils import secure_filename

from app import db
from app.auth import auth
from app.auth.forms import RegisterForm, LoginForm
from app.models.user import User


def save_profile_photo(uploaded_photo):
    """
    Save a profile photo in:
    app/static/uploads/profiles/
    """

    if not uploaded_photo or not uploaded_photo.filename:
        return None

    original_filename = secure_filename(
        uploaded_photo.filename
    )

    extension = original_filename.rsplit(".", 1)[1].lower()

    unique_filename = (
        f"profile_{uuid4().hex}.{extension}"
    )

    profile_folder = current_app.config[
        "PROFILE_UPLOAD_FOLDER"
    ]

    os.makedirs(
        profile_folder,
        exist_ok=True
    )

    file_path = os.path.join(
        profile_folder,
        unique_filename
    )

    uploaded_photo.save(file_path)

    return unique_filename


@auth.route("/register", methods=["GET", "POST"])
def register():


    form = RegisterForm()

    if form.validate_on_submit():

        email = form.email.data.strip().lower()

        existing_email = User.query.filter_by(
            email=email
        ).first()

        if existing_email:
            flash(
                "An account already exists with this email.",
                "danger"
            )
            return redirect(
                url_for("auth.register")
            )

        role = form.role.data

        roll_number = (
            form.roll_number.data.strip()
            if form.roll_number.data
            else None
        )

        registration_number = (
            form.registration_number.data.strip()
            if form.registration_number.data
            else None
        )

        employee_id = (
            form.employee_id.data.strip()
            if form.employee_id.data
            else None
        )

        # Student validation
        if role == "student":

            if not roll_number:
                flash(
                    "Roll number is required for student accounts.",
                    "danger"
                )
                return render_template(
                    "auth/register.html",
                    form=form
                )

            if not registration_number:
                flash(
                    "Registration number is required for student accounts.",
                    "danger"
                )
                return render_template(
                    "auth/register.html",
                    form=form
                )

            if not form.program.data:
                flash(
                    "Program is required for student accounts.",
                    "danger"
                )
                return render_template(
                    "auth/register.html",
                    form=form
                )

            if not form.semester.data:
                flash(
                    "Semester is required for student accounts.",
                    "danger"
                )
                return render_template(
                    "auth/register.html",
                    form=form
                )

        # Staff validation
        if role != "student" and not employee_id:
            flash(
                "Employee ID is required for staff accounts.",
                "danger"
            )
            return render_template(
                "auth/register.html",
                form=form
            )

        if roll_number:
            existing_roll = User.query.filter_by(
                roll_number=roll_number
            ).first()

            if existing_roll:
                flash(
                    "This roll number is already registered.",
                    "danger"
                )
                return render_template(
                    "auth/register.html",
                    form=form
                )

        if registration_number:
            existing_registration = User.query.filter_by(
                registration_number=registration_number
            ).first()

            if existing_registration:
                flash(
                    "This registration number is already registered.",
                    "danger"
                )
                return render_template(
                    "auth/register.html",
                    form=form
                )

        if employee_id:
            existing_employee = User.query.filter_by(
                employee_id=employee_id
            ).first()

            if existing_employee:
                flash(
                    "This employee ID is already registered.",
                    "danger"
                )
                return render_template(
                    "auth/register.html",
                    form=form
                )

        profile_photo_name = None

        try:
            profile_photo_name = save_profile_photo(
                form.profile_photo.data
            )

            user = User(
                name=form.name.data.strip(),
                email=email,
                phone_number=(
                    form.phone_number.data.strip()
                    if form.phone_number.data
                    else None
                ),
                department=(
                    form.department.data.strip()
                    if form.department.data
                    else None
                ),
                role=role,
                roll_number=(
                    roll_number
                    if role == "student"
                    else None
                ),
                registration_number=(
                    registration_number
                    if role == "student"
                    else None
                ),
                program=(
                    form.program.data
                    if role == "student"
                    else None
                ),
                semester=(
                    form.semester.data
                    if role == "student"
                    else None
                ),
                employee_id=(
                    employee_id
                    if role != "student"
                    else None
                ),
                designation=(
                    form.designation.data.strip()
                    if role != "student"
                    and form.designation.data
                    else None
                ),
                profile_photo=profile_photo_name
            )

            user.set_password(
                form.password.data
            )

            db.session.add(user)
            db.session.commit()

            flash(
                "Your account was created successfully. "
                "Please log in.",
                "success"
            )

            return redirect(
                url_for("auth.login")
            )

        except Exception as error:
            db.session.rollback()

            if profile_photo_name:
                photo_path = os.path.join(
                    current_app.config[
                        "PROFILE_UPLOAD_FOLDER"
                    ],
                    profile_photo_name
                )

                if os.path.exists(photo_path):
                    os.remove(photo_path)

            print(
                f"Registration error: {error}"
            )

            flash(
                "The account could not be created. "
                "Please try again.",
                "danger"
            )

    return render_template(
        "auth/register.html",
        form=form
    )


@auth.route("/login", methods=["GET", "POST"])
def login():

    form = LoginForm()

    if form.validate_on_submit():

        email = form.email.data.strip().lower()

        user = User.query.filter_by(
            email=email
        ).first()

        if not user or not user.check_password(
            form.password.data
        ):
            flash(
                "Invalid email or password.",
                "danger"
            )

            return render_template(
                "auth/login.html",
                form=form
            )

        login_user(user)

        # -----------------------------
        # Redirect according to role
        # -----------------------------

        if user.role == "student":
            return redirect(
                url_for("student.dashboard")
            )

        elif user.role == "junior_assistant":
            return redirect(
                url_for("junior.dashboard")
            )

        elif user.role == "superintendent":
            return redirect(
                url_for("superintendent.dashboard")
            )

        elif user.role == "dean":
            return redirect(
                url_for("dean.dashboard")
            )

        elif user.role == "director":
            return redirect(
                url_for("director.dashboard")
            )

        elif user.role == "admin":
            return redirect(
                url_for("main.admin_dashboard")
            )

        flash(
            "Unknown user role.",
            "danger"
        )

        logout_user()

        return redirect(
            url_for("auth.login")
        )

    return render_template(
        "auth/login.html",
        form=form
    )

@auth.route("/logout")
@login_required
def logout():

    logout_user()

    flash(
        "You have been logged out.",
        "success"
    )

    return redirect(
        url_for("main.home")
    )