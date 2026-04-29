from flask import Blueprint

scores = Blueprint('scores', __name__)

from . import views
