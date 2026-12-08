from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, DateTimeField, SubmitField, BooleanField, FileField, FloatField, SelectField
from wtforms.validators import DataRequired, Optional, NumberRange

class TareaForm(FlaskForm):
    titulo = StringField('Nombre de la tarea', validators=[DataRequired()])
    trimestre = SelectField('Trimestre', choices=[('1', '1er Trimestre'), ('2', '2do Trimestre'), ('3', '3er Trimestre')], validators=[DataRequired()])
    tipo = SelectField('Tipo de Evaluación', choices=[('TAREA', 'Tarea (sobre 10)'), ('PRACTICA', 'Práctica (sobre 5)'), ('EXAMEN', 'Examen (sobre 25)')], validators=[DataRequired()])
    metodo_evaluacion = SelectField('Método de Evaluación', choices=[('entrega', 'Evaluar (El alumno sube archivo)'), ('directa', 'Calificar (El docente pone la nota)')], validators=[Optional()])
    
    descripcion = TextAreaField('Descripción')
    fecha_entrega = DateTimeField('Fecha y hora límite', format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    archivo_url = StringField('Enlace URL (Opcional)')
    archivo_pdf = FileField('Subir Archivo PDF (Opcional)')
    importante = BooleanField('Marcar como importante')
    submit = SubmitField('GUARDAR TAREA')

class EntregaForm(FlaskForm):
    comentario = TextAreaField('Comentario (Opcional)')
    archivo_url = StringField('Enlace URL (Opcional)')
    archivo_pdf = FileField('Subir Archivo PDF (Opcional)')
    submit = SubmitField('ENTREGAR TAREA')

class CalificarForm(FlaskForm):
    nota_final = FloatField('Calificación', validators=[Optional(), NumberRange(min=0, message="La nota no puede ser negativa")])
    feedback = TextAreaField('Retroalimentación')
    submit = SubmitField('GUARDAR CALIFICACIÓN')

class ExtenderPlazoForm(FlaskForm):
    nueva_fecha = DateTimeField('Nueva Fecha y Hora (Rezago)', format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    submit = SubmitField('HABILITAR REZAGO')

class PuntosExtraForm(FlaskForm):
    trimestre = SelectField('Trimestre', choices=[('1', '1er Trimestre'), ('2', '2do Trimestre'), ('3', '3er Trimestre')], validators=[DataRequired()])
    puntos = FloatField('Puntos a sumar', validators=[DataRequired()])
    submit = SubmitField('AÑADIR PUNTOS EXTRA')