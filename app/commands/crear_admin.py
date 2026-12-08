import click
from flask.cli import with_appcontext
from app.models import db, User, Role

@click.command('crear-admin')
@with_appcontext
def crear_admin_command():
    """Crea el usuario Administrador si no existe."""
    role = Role.query.filter_by(nombre='admin').first()
    if not role:
        print("Error: No existe el rol 'admin' en la base de datos.")
        return

    admin = User.query.filter_by(ci='000000').first()
    if not admin:
        admin = User(
            nombres='ADMIN',
            apellido_paterno='SISTEMA',
            apellido_materno='',
            ci='000000',
            email='admin@correo.com',
            role_id=role.id
        )
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        print("✅ Administrador creado con éxito (CI: 000000 / Contraseña: admin123)")
    else:
        print("ℹ️ El Administrador ya existe.")