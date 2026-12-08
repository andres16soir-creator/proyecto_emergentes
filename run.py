import os
from app import create_app, db
from app.models import Role, EstadoTarea, Curso, User

app = create_app()
os.makedirs(app.instance_path, exist_ok=True)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

with app.app_context():
    db.create_all()

    if not Role.query.first():
        db.session.add_all([
            Role(nombre='estudiante'),
            Role(nombre='docente'),
            Role(nombre='admin')
        ])

    if not EstadoTarea.query.first():
        db.session.add_all([
            EstadoTarea(nombre='En curso'),
            EstadoTarea(nombre='Rezagado')
        ])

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

if __name__ == '__main__':
    app.run(debug=True)