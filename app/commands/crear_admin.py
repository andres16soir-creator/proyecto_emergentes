import click
from flask.cli import with_appcontext
from app.models import db, User, Role, Curso, EstadoTarea

@click.command('crear-admin')
@with_appcontext
def crear_admin_command():
    """Crea las tablas si no existen y luego crea el usuario Administrador."""
    
    # 1. Crear todas las tablas (si no existen)
    db.create_all()
    
    # 2. Insertar roles básicos si la tabla está vacía
    if not Role.query.first():
        db.session.add_all([
            Role(nombre='estudiante'),
            Role(nombre='docente'),
            Role(nombre='admin')
        ])
        db.session.commit()
        
    # 3. Insertar estados de tarea si la tabla está vacía
    if not EstadoTarea.query.first():
        db.session.add_all([
            EstadoTarea(nombre='En curso'),
            EstadoTarea(nombre='Rezagado')
        ])
        db.session.commit()
        
    # 4. Insertar materias si la tabla está vacía
    if not Curso.query.first():
        materias = [
            "INGENIERIA DE SOFTWARE",
            "INGENIERIA LEGAL Y ETICA",
            "TECNOLOGIAS EMERGENTES",
            "SISTEMAS DE INFORMACION GEOGRAFICA",
            "INGENIERIA ECONOMICA",
            "INGENIERIA DE SISTEMAS",
            "INGENIERIA DE REDES"
        ]
        for idx, nombre in enumerate(materias):
            db.session.add(Curso(nombre=nombre, codigo=f"MAT-{idx+1}"))
        db.session.commit()

    # 5. Finalmente, crear al Administrador
    role = Role.query.filter_by(nombre='admin').first()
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