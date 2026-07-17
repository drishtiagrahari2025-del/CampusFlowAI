from flask import Blueprint


director = Blueprint(
    "director",
    __name__,
    url_prefix="/director"
)


from app.director import routes
