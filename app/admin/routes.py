from functools import wraps
from flask import render_template, redirect, url_for, flash, request, abort, session
from flask_login import current_user, login_required, login_user
from app.admin import bp
from app.models import db, User, Tarea, Role, Curso, Entrega, Notificacion, Archivo, Inscripcion

def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.role or current_user.role.nombre != 'admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/dashboard')
@admin_required
def dashboard():
    stats = {
        'usuarios': User.query.count(),
        'tareas': Tarea.query.count(),
        'pendientes': Tarea.query.filter_by(estado_id=1).count(),
    }
    return render_template('admin/dashboard.html', stats=stats)

@bp.route('/usuarios')
@admin_required
def usuarios():
    query = request.args.get('q', '')
    if query:
        lista_usuarios = User.query.filter(
            (User.ci.ilike(f'%{query}%')) | 
            (User.email.ilike(f'%{query}%')) |
            (User.nombres.ilike(f'%{query}%')) |
            (User.apellido_paterno.ilike(f'%{query}%')) |
            (User.apellido_materno.ilike(f'%{query}%'))
        ).order_by(User.role_id).all()
    else:
        lista_usuarios = User.query.order_by(User.role_id).all()
    return render_template('admin/usuarios.html', usuarios=lista_usuarios, query=query)

@bp.route('/usuario/editar/<int:id>', methods=['GET', 'POST'])
@admin_required
def editar_usuario(id):
    usuario = User.query.get_or_404(id)
    if request.method == 'POST':
        usuario.nombres = request.form.get('nombres').upper()
        
        ap_paterno = request.form.get('apellido_paterno', '').upper().strip()
        ap_materno = request.form.get('apellido_materno', '').upper().strip()
        
        if not ap_paterno and not ap_materno:
            flash('Debes ingresar al menos un apellido.', 'danger')
            return redirect(url_for('admin.editar_usuario', id=usuario.id))
            
        usuario.apellido_paterno = ap_paterno
        usuario.apellido_materno = ap_materno
        usuario.ci = request.form.get('ci')
        usuario.email = request.form.get('email')
        
        nuevo_rol_id = int(request.form.get('role_id'))
        usuario.role_id = nuevo_rol_id
        
        nuevo_rol = Role.query.get(nuevo_rol_id)
        if nuevo_rol.nombre == 'docente':
            curso_id = request.form.get('curso_id')
            usuario.curso_id = int(curso_id) if curso_id else None
        else:
            usuario.curso_id = None

        if nuevo_rol.nombre == 'estudiante':
            Inscripcion.query.filter_by(usuario_id=usuario.id).delete()
            materias_seleccionadas = request.form.getlist('materias')
            for curso_id in materias_seleccionadas:
                inscripcion = Inscripcion(usuario_id=usuario.id, curso_id=int(curso_id))
                db.session.add(inscripcion)

        nueva_password = request.form.get('password')
        if nueva_password and nueva_password.strip() != "":
            usuario.set_password(nueva_password)

        db.session.commit()
        flash('Usuario actualizado correctamente.', 'success')
        return redirect(url_for('admin.usuarios'))
        
    roles = Role.query.all()
    cursos = Curso.query.all()
    return render_template('admin/editar_usuario.html', usuario=usuario, roles=roles, cursos=cursos)

@bp.route('/usuario/eliminar/<int:id>', methods=['POST'])
@admin_required
def eliminar_usuario(id):
    usuario = User.query.get_or_404(id)
    if usuario.id == current_user.id:
        flash('No puedes eliminar tu propia cuenta.', 'danger')
        return redirect(url_for('admin.usuarios'))
    
    entregas = Entrega.query.filter_by(usuario_id=usuario.id).all()
    for e in entregas:
        Archivo.query.filter_by(entrega_id=e.id).delete()
        db.session.delete(e)
    
    Notificacion.query.filter_by(usuario_id=usuario.id).delete()
    Inscripcion.query.filter_by(usuario_id=usuario.id).delete()

    tareas = Tarea.query.filter_by(creador_id=usuario.id).all()
    for t in tareas:
        Archivo.query.filter_by(tarea_id=t.id).delete()
        db.session.delete(t)
        
    db.session.delete(usuario)
    db.session.commit()
    flash('Usuario eliminado permanentemente.', 'success')
    return redirect(url_for('admin.usuarios'))

@bp.route('/usuario/suplantar/<int:id>')
@admin_required
def suplantar_usuario(id):
    usuario = User.query.get_or_404(id)
    if usuario.id == current_user.id:
        flash('Ya eres este usuario.', 'warning')
        return redirect(url_for('admin.usuarios'))
    
    session['admin_id'] = current_user.id
    login_user(usuario)
    flash(f'Ahora estás actuando como {usuario.role.nombre}: {usuario.username}', 'info')
    return redirect(url_for('tasks.index'))

@bp.route('/volver_admin')
def volver_admin():
    admin_id = session.get('admin_id')
    if admin_id:
        admin_user = User.query.get(admin_id)
        if admin_user:
            login_user(admin_user)
            session.pop('admin_id', None)
            flash('Has vuelto a tu cuenta de Administrador.', 'success')
            return redirect(url_for('admin.usuarios'))
    return redirect(url_for('auth.login'))