from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from config import config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录以访问此页面。'

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)
    
    db.init_app(app)
    login_manager.init_app(app)
    
    from .main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    from .auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from .members import members as members_blueprint
    app.register_blueprint(members_blueprint, url_prefix='/members')
    
    from .activities import activities as activities_blueprint
    app.register_blueprint(activities_blueprint, url_prefix='/activities')
    
    from .learnings import learnings as learnings_blueprint
    app.register_blueprint(learnings_blueprint, url_prefix='/learnings')
    
    from .reports import reports as reports_blueprint
    app.register_blueprint(reports_blueprint, url_prefix='/reports')
    
    from .scores import scores as scores_blueprint
    app.register_blueprint(scores_blueprint, url_prefix='/scores')
    
    return app

from app import models
