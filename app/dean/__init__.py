from flask import Blueprint


dean = Blueprint(
    "dean",
    __name__,
    url_prefix="/dean",
)


from app.dean import routes
