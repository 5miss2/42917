from flask import Blueprint

learnings = Blueprint('learnings', __name__)

from . import views
