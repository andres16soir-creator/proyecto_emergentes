import os
from datetime import datetime
from flask import Flask, redirect, url_for
from flask_login import LoginManager
from config import Config
from app.models import db, User

login_manager = LoginManager()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Debes iniciar sesión para acceder.'
    login_manager.login_message_category = 'warning'

    # Registro de Blueprints
    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from app.tasks import bp as tasks_bp
    app.register_blueprint(tasks_bp, url_prefix='/tasks')

    from app.admin import bp as admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Inyectar 'now' en las plantillas
    @app.context_processor
    def inject_now():
        return {'now': datetime.now()}

    # RUTA RAÍZ PARA REDIRIGIR AL LOGIN
    @app.route('/')
    def index():
        return redirect(url_for('auth.login'))

    # Registrar el comando personalizado (¡CORREGIDO AQUÍ!)
    from app.commands.crear_admin import crear_admin_command
    app.cli.add_command(crear_admin_command)

    return app

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))