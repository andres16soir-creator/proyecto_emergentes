from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app.auth import bp
from app.models import db, User, Role, Curso, Inscripcion
from app.auth.forms import LoginForm, RegisterForm

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('tasks.index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(ci=form.ci.data).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            flash('Bienvenido de vuelta', 'success')
            return redirect(request.args.get('next') or url_for('tasks.index'))
        flash('CI o contraseña incorrectos', 'danger')
    return render_template('auth/login.html', form=form)

@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('tasks.index'))
    form = RegisterForm()
    form.materias.choices = [(c.id, c.nombre) for c in Curso.query.all()]
    
    if form.validate_on_submit():
        # EL SISTEMA DECIDE EL ROL BASADO EN LA CLAVE
        curso_obj = Curso.query.filter_by(nombre=form.clave_acceso.data.upper()).first()
        
        if curso_obj:
            rol_final = 'docente'
            materias_seleccionadas = []
        else:
            rol_final = 'estudiante'
            materias_seleccionadas = form.materias.data
            if not materias_seleccionadas:
                flash('Como estudiante, debes seleccionar al menos una materia para inscribirte.', 'danger')
                return render_template('auth/register.html', form=form)

        role_obj = Role.query.filter_by(nombre=rol_final).first()

        ap_paterno = form.apellido_paterno.data.upper().strip() if form.apellido_paterno.data else ''
        ap_materno = form.apellido_materno.data.upper().strip() if form.apellido_materno.data else ''

        user = User(
            nombres=form.nombres.data.upper(),
            apellido_paterno=ap_paterno,
            apellido_materno=ap_materno,
            ci=form.ci.data,
            email=form.email.data,
            role_id=role_obj.id,
            curso_id=curso_obj.id if curso_obj else None
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        if rol_final == 'estudiante' and materias_seleccionadas:
            for curso_id in materias_seleccionadas:
                inscripcion = Inscripcion(usuario_id=user.id, curso_id=curso_id)
                db.session.add(inscripcion)
            db.session.commit()

        flash('Cuenta creada exitosamente. Ya puedes iniciar sesión con tu CI.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html', form=form)

@bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))