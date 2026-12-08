from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField, SelectField, SelectMultipleField, widgets, HiddenField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError, Optional
from app.models import Curso, User

class MultiCheckboxField(SelectMultipleField):
    widget = widgets.ListWidget(prefix_label=False)
    option_widget = widgets.CheckboxInput()

class LoginForm(FlaskForm):
    ci = StringField('Carnet de Identidad (CI)', validators=[DataRequired(message="El CI es obligatorio.")])
    password = PasswordField('Contraseña', validators=[DataRequired(message="La contraseña es obligatoria.")])
    remember = BooleanField('Recordarme')
    submit = SubmitField('INGRESAR')

class RegisterForm(FlaskForm):
    nombres = StringField('Nombres', validators=[DataRequired(message="Los nombres son obligatorios.")])
    apellido_paterno = StringField('Apellido Paterno', validators=[Optional()])
    apellido_materno = StringField('Apellido Materno', validators=[Optional()])
    ci = StringField('Carnet de Identidad (CI)', validators=[DataRequired(message="El CI es obligatorio."), Length(min=5, max=20, message="El CI debe tener entre 5 y 20 caracteres.")])
    
    email = StringField('Correo', validators=[DataRequired(message="El correo es obligatorio."), Email(message="Ingresa un correo válido.")])
    password = PasswordField('Contraseña', validators=[DataRequired(message="La contraseña es obligatoria."), Length(min=6, message="La contraseña debe tener al menos 6 caracteres.")])
    confirm = PasswordField('Repetir contraseña', validators=[DataRequired(message="Debes repetir la contraseña."), EqualTo('password', message="Las contraseñas no coinciden.")])
    
    # QUITAMOS DataRequired AQUÍ
    rol = SelectField('Tipo de Cuenta', choices=[('estudiante', 'Estudiante'), ('docente', 'Docente')], validators=[Optional()])
    
    clave_acceso = PasswordField('Clave de Acceso', validators=[DataRequired(message="La clave de acceso es obligatoria.")])
    materias = MultiCheckboxField('Selecciona tus Materias', coerce=int)
    
    submit = SubmitField('Crear Cuenta')

    def validate_ci(self, field):
        if User.query.filter_by(ci=field.data).first():
            raise ValidationError('Ya existe una cuenta registrada con este CI.')

    def validate_email(self, field):
        if User.query.filter_by(email=field.data).first():
            raise ValidationError('Este correo electrónico ya está registrado.')

    def validate_clave_acceso(self, field):
        # La validación de la clave se hace aquí, sin importar el rol seleccionado
        curso = Curso.query.filter_by(nombre=field.data.upper()).first()
        if not curso and field.data != 'ESTUDIANTE2026':
            raise ValidationError('La clave es incorrecta. Debe ser el nombre de una materia o la clave ESTUDIANTE2026.')

    def validate(self, extra_validators=None):
        if not super().validate(extra_validators):
            return False
            
        paterno = self.apellido_paterno.data or ""
        materno = self.apellido_materno.data or ""
        
        if not paterno.strip() and not materno.strip():
            self.apellido_materno.errors.append('Debes completar al menos uno de los dos apellidos.')
            return False
            
        return True