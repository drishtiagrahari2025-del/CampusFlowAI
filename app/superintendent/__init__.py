import os

from flask import Blueprint


CURRENT_FOLDER = os.path.dirname(
    os.path.abspath(__file__)
)

APP_FOLDER = os.path.dirname(
    CURRENT_FOLDER
)

TEMPLATE_FOLDER = os.path.join(
    APP_FOLDER,
    "templates"
)


superintendent = Blueprint(
    "superintendent",
    __name__,
    url_prefix="/superintendent",
    template_folder=TEMPLATE_FOLDER,
)


from app.superintendent import routes