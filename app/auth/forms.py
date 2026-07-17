from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed

from wtforms import (
    StringField,
    PasswordField,
    SubmitField,
    SelectField,
    IntegerField
)

from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    Optional,
    NumberRange
)


class RegisterForm(FlaskForm):

    name = StringField(
        "Full Name",
        validators=[
            DataRequired(),
            Length(min=2, max=120)
        ]
    )

    email = StringField(
        "Email",
        validators=[
            DataRequired(),
            Email(),
            Length(max=150)
        ]
    )

    phone_number = StringField(
        "Phone Number",
        validators=[
            Optional(),
            Length(max=20)
        ]
    )

    department = StringField(
        "Department",
        validators=[
            Optional(),
            Length(max=120)
        ]
    )

    role = SelectField(
    "Role",
    choices=[
        ("student", "Student")
    ],
    validators=[DataRequired()]
)

    # Student fields
    roll_number = StringField(
        "Roll Number",
        validators=[
            Optional(),
            Length(max=50)
        ]
    )

    registration_number = StringField(
        "Registration Number",
        validators=[
            Optional(),
            Length(max=50)
        ]
    )

    program = SelectField(
        "Program",
        choices=[
            ("", "Select Program"),
            ("B.Tech", "B.Tech"),
            ("M.Tech", "M.Tech"),
            ("BCA", "BCA"),
            ("MCA", "MCA"),
            ("BBA", "BBA"),
            ("MBA", "MBA"),
            ("PhD", "PhD"),
            ("Other", "Other")
        ],
        validators=[Optional()]
    )

    semester = IntegerField(
        "Semester",
        validators=[
            Optional(),
            NumberRange(min=1, max=12)
        ]
    )

    # Staff fields
    employee_id = StringField(
        "Employee ID",
        validators=[
            Optional(),
            Length(max=50)
        ]
    )

    designation = StringField(
        "Designation",
        validators=[
            Optional(),
            Length(max=120)
        ]
    )

    profile_photo = FileField(
        "Profile Photo",
        validators=[
            Optional(),
            FileAllowed(
                ["jpg", "jpeg", "png", "webp"],
                "Only JPG, JPEG, PNG and WEBP images are allowed."
            )
        ]
    )

    password = PasswordField(
        "Password",
        validators=[
            DataRequired(),
            Length(
                min=8,
                message="Password must contain at least 8 characters."
            )
        ]
    )

    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo(
                "password",
                message="Passwords must match."
            )
        ]
    )

    submit = SubmitField("Create Account")


class LoginForm(FlaskForm):

    email = StringField(
        "Email",
        validators=[
            DataRequired(),
            Email()
        ]
    )

    password = PasswordField(
        "Password",
        validators=[
            DataRequired()
        ]
    )

    submit = SubmitField("Login")