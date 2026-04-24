from flask import Blueprint

parent = Blueprint('parent', __name__)

from app.parent import routes
