from flask import Blueprint, render_template
from flask_login import login_required

main = Blueprint("main", __name__)


@main.route("/")
def home():
    return render_template("landing/index.html")









@main.route("/admin/dashboard")
@login_required
def admin_dashboard():
    return "<h1>Admin Dashboard</h1>"