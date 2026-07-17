from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    name = db.Column(
        db.String(120),
        nullable=False
    )

    email = db.Column(
        db.String(150),
        unique=True,
        nullable=False,
        index=True
    )

    password = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        db.String(50),
        nullable=False,
        default="student"
    )

    department = db.Column(
        db.String(120),
        nullable=True
    )

    phone_number = db.Column(
        db.String(20),
        nullable=True
    )

    profile_photo = db.Column(
        db.String(255),
        nullable=True
    )

    # Student-specific information
    roll_number = db.Column(
        db.String(50),
        unique=True,
        nullable=True
    )

    registration_number = db.Column(
        db.String(50),
        unique=True,
        nullable=True
    )

    program = db.Column(
        db.String(100),
        nullable=True
    )

    semester = db.Column(
        db.Integer,
        nullable=True
    )

    # Staff-specific information
    employee_id = db.Column(
        db.String(50),
        unique=True,
        nullable=True
    )

    designation = db.Column(
        db.String(120),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    applications = db.relationship(
        "Application",
        backref="student",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def set_password(self, password):
        self.password = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password, password)

    def is_student(self):
        return self.role == "student"

    def is_staff(self):
        return self.role in {
            "junior_assistant",
            "superintendent",
            "dean",
            "director",
            "admin"
        }

    def __repr__(self):
        return f"<User {self.email}>"