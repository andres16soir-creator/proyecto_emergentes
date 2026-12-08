from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)
    usuarios = db.relationship('User', backref='role', lazy=True)

class User(UserMixin, db.Model):
    __tablename__ = 'usuarios'
    id = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(100), nullable=False)
    apellido_paterno = db.Column(db.String(100), nullable=False)
    apellido_materno = db.Column(db.String(100), nullable=False)
    ci = db.Column(db.String(20), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'), nullable=False)
    curso_id = db.Column(db.Integer, db.ForeignKey('cursos.id'), nullable=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.now)

    curso = db.relationship('Curso', foreign_keys=[curso_id])
    tareas_creadas = db.relationship('Tarea', backref='creador', lazy=True, foreign_keys='Tarea.creador_id')
    entregas = db.relationship('Entrega', backref='estudiante', lazy=True)
    notificaciones = db.relationship('Notificacion', backref='usuario', lazy=True, cascade='all, delete-orphan')
    cursos_inscritos = db.relationship('Inscripcion', backref='estudiante', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def username(self):
        return f"{self.nombres} {self.apellido_paterno}"

class Curso(db.Model):
    __tablename__ = 'cursos'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    codigo = db.Column(db.String(20), unique=True, nullable=False)

    tareas = db.relationship('Tarea', backref='curso', lazy=True)
    inscripciones = db.relationship('Inscripcion', backref='curso', lazy=True, cascade='all, delete-orphan')

class EstadoTarea(db.Model):
    __tablename__ = 'estados_tarea'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), nullable=False, unique=True)

class Tarea(db.Model):
    __tablename__ = 'tareas'
    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text, nullable=True)
    fecha_entrega = db.Column(db.DateTime, nullable=False)
    fecha_limite_rezago = db.Column(db.DateTime, nullable=True)
    importante = db.Column(db.Boolean, default=False)
    fecha_creacion = db.Column(db.DateTime, default=datetime.now)
    
    tipo = db.Column(db.String(20), nullable=False, default='TAREA')
    metodo_evaluacion = db.Column(db.String(20), nullable=False, default='entrega')
    trimestre = db.Column(db.Integer, nullable=False, default=1) # <-- NUEVO CAMPO

    estado_id = db.Column(db.Integer, db.ForeignKey('estados_tarea.id'), default=1)
    curso_id = db.Column(db.Integer, db.ForeignKey('cursos.id'), nullable=True)
    creador_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)

    estado = db.relationship('EstadoTarea', backref='tareas')
    entregas = db.relationship('Entrega', backref='tarea', lazy=True, cascade='all, delete-orphan')
    archivos = db.relationship('Archivo', backref='tarea', lazy=True, cascade='all, delete-orphan')

class Entrega(db.Model):
    __tablename__ = 'entregas'
    id = db.Column(db.Integer, primary_key=True)
    tarea_id = db.Column(db.Integer, db.ForeignKey('tareas.id'), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    comentario = db.Column(db.Text, nullable=True)
    nota_final = db.Column(db.Float, nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    es_rezagado = db.Column(db.Boolean, default=False)
    puntos_extra = db.Column(db.Float, nullable=False, default=0.0) # <-- NUEVO CAMPO
    fecha_entrega = db.Column(db.DateTime, default=datetime.now)

    archivos = db.relationship('Archivo', backref='entrega', lazy=True, cascade='all, delete-orphan')

class Inscripcion(db.Model):
    __tablename__ = 'inscripciones'
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    curso_id = db.Column(db.Integer, db.ForeignKey('cursos.id'), nullable=False)
    fecha_inscripcion = db.Column(db.DateTime, default=datetime.now)
    __table_args__ = (db.UniqueConstraint('usuario_id', 'curso_id', name='uq_usuario_curso'),)

class Archivo(db.Model):
    __tablename__ = 'archivos'
    id = db.Column(db.Integer, primary_key=True)
    nombre_original = db.Column(db.String(255), nullable=False)
    ruta_guardada = db.Column(db.String(500), nullable=False)
    tipo_archivo = db.Column(db.String(50), nullable=False)
    tamano = db.Column(db.Integer, nullable=True)
    fecha_subida = db.Column(db.DateTime, default=datetime.now)
    
    tarea_id = db.Column(db.Integer, db.ForeignKey('tareas.id'), nullable=True)
    entrega_id = db.Column(db.Integer, db.ForeignKey('entregas.id'), nullable=True)

class Notificacion(db.Model):
    __tablename__ = 'notificaciones'
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    mensaje = db.Column(db.String(255), nullable=False)
    leido = db.Column(db.Boolean, default=False)
    fecha = db.Column(db.DateTime, default=datetime.now)