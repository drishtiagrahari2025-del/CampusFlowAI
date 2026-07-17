from flask import Blueprint


junior = Blueprint(
    "junior",
    __name__,
    url_prefix="/junior"
)


from app.junior import routes