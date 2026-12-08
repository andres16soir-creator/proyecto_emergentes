import os
from flask import render_template, redirect, url_for, flash, request, jsonify, current_app, abort, make_response
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app.tasks import bp
from app.models import db, Tarea, Curso, EstadoTarea, Entrega, User, Archivo, Notificacion, Inscripcion
from app.tasks.forms import TareaForm, EntregaForm, CalificarForm, ExtenderPlazoForm, PuntosExtraForm
from datetime import datetime
from weasyprint import HTML

def guardar_archivo_fisico(file):
    if file:
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"{timestamp}_{filename}"
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        file.save(filepath)
        return filename, file.content_length
    return None, 0

def calcular_puntajes_alumno(tareas, entregas_dict):
    resultados = {
        '1': {'tarea': 0.0, 'practica': 0.0, 'examen': 0.0, 'extra': 0.0, 'total': 0.0},
        '2': {'tarea': 0.0, 'practica': 0.0, 'examen': 0.0, 'extra': 0.0, 'total': 0.0},
        '3': {'tarea': 0.0, 'practica': 0.0, 'examen': 0.0, 'extra': 0.0, 'total': 0.0}
    }
    
    # Límites por trimestre
    limites = {'1': 30.0, '2': 30.0, '3': 40.0}
    
    for trimestre in ['1', '2', '3']:
        tareas_trimestre = [t for t in tareas if str(t.trimestre) == trimestre]
        
        notas_tareas = []
        suma_practicas_raw = 0.0
        suma_examenes_raw = 0.0
        suma_extras_raw = 0.0
        
        for t in tareas_trimestre:
            entrega = entregas_dict.get(t.id)
            if entrega:
                suma_extras_raw += entrega.puntos_extra or 0.0
                if entrega.nota_final is not None:
                    if t.tipo == 'TAREA':
                        notas_tareas.append(entrega.nota_final)
                    elif t.tipo == 'PRACTICA':
                        suma_practicas_raw += entrega.nota_final
                    elif t.tipo == 'EXAMEN':
                        suma_examenes_raw += entrega.nota_final

        # Calcular puntaje real obtenido
        nota_promedio_tareas = (sum(notas_tareas) / len(notas_tareas)) if notas_tareas else 0.0
        puntaje_tareas_real = (nota_promedio_tareas / 10) * 3.33
        
        puntaje_practicas_real = suma_practicas_raw
        puntaje_examenes_real = suma_examenes_raw
        
        puntaje_actual_sin_extra = puntaje_tareas_real + puntaje_practicas_real + puntaje_examenes_real
        
        # Calcular espacio disponible para puntos extras
        espacio_disponible = limites[trimestre] - puntaje_actual_sin_extra
        
        # Validar que los extras no superen el espacio disponible
        if suma_extras_raw > espacio_disponible:
            suma_extras_final = espacio_disponible if espacio_disponible > 0 else 0.0
        else:
            suma_extras_final = suma_extras_raw
            
        # Guardar resultados
        resultados[trimestre]['tarea'] = puntaje_tareas_real
        resultados[trimestre]['practica'] = puntaje_practicas_real
        resultados[trimestre]['examen'] = puntaje_examenes_real
        resultados[trimestre]['extra'] = suma_extras_final
        resultados[trimestre]['total'] = puntaje_actual_sin_extra + suma_extras_final

    return resultados

@bp.route('/')
@login_required
def index():
    if current_user.role.nombre == 'docente':
        tareas = Tarea.query.filter_by(creador_id=current_user.id).order_by(Tarea.trimestre, Tarea.fecha_entrega).all()
    else:
        tareas = Tarea.query.order_by(Tarea.trimestre, Tarea.fecha_entrega).all()
    cursos = Curso.query.all()
    return render_template('tasks/index.html', tareas=tareas, cursos=cursos)

@bp.route('/agregar', methods=['GET', 'POST'])
@login_required
def agregar():
    if current_user.role.nombre not in ['docente', 'admin']:
        flash('Solo los docentes pueden crear tareas desde este panel.', 'danger')
        return redirect(url_for('tasks.index'))
        
    form = TareaForm()
    if form.validate_on_submit():
        curso_id = current_user.curso_id if current_user.curso_id else request.form.get('curso_id')
        
        nueva = Tarea(
            titulo=form.titulo.data,
            trimestre=int(form.trimestre.data),
            tipo=form.tipo.data,
            metodo_evaluacion=form.metodo_evaluacion.data if form.tipo.data == 'EXAMEN' else 'entrega',
            descripcion=form.descripcion.data,
            fecha_entrega=form.fecha_entrega.data,
            curso_id=curso_id,
            estado_id=1,
            creador_id=current_user.id,
            importante=form.importante.data
        )
        db.session.add(nueva)
        db.session.commit()

        nombre_pdf, tamano = guardar_archivo_fisico(form.archivo_pdf.data)
        if nombre_pdf:
            archivo = Archivo(nombre_original=form.archivo_pdf.data.filename, ruta_guardada=nombre_pdf, tipo_archivo='pdf', tamano=tamano, tarea_id=nueva.id)
            db.session.add(archivo)
            
        if form.archivo_url.data:
            archivo_url = Archivo(nombre_original='Enlace Externo', ruta_guardada=form.archivo_url.data, tipo_archivo='url', tarea_id=nueva.id)
            db.session.add(archivo_url)

        estudiantes = User.query.join(Inscripcion).filter(Inscripcion.curso_id == curso_id, User.role_id == 1).all()
        for est in estudiantes:
            noti = Notificacion(usuario_id=est.id, mensaje=f"Nueva {nueva.tipo.lower()} asignada: {nueva.titulo}")
            db.session.add(noti)

        db.session.commit()
        flash('Tarea asignada exitosamente.', 'success')
        return redirect(url_for('tasks.index'))
    return render_template('tasks/agregar.html', form=form)

@bp.route('/editar_tarea/<int:id>', methods=['GET', 'POST'])
@login_required
def editar_tarea(id):
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)
    
    tarea = Tarea.query.get_or_404(id)
    form = TareaForm(obj=tarea)
    
    if form.validate_on_submit():
        tarea.titulo = form.titulo.data
        tarea.trimestre = int(form.trimestre.data)
        tarea.tipo = form.tipo.data
        tarea.metodo_evaluacion = form.metodo_evaluacion.data if form.tipo.data == 'EXAMEN' else 'entrega'
        tarea.descripcion = form.descripcion.data
        tarea.fecha_entrega = form.fecha_entrega.data
        tarea.importante = form.importante.data
        
        nombre_pdf, tamano = guardar_archivo_fisico(form.archivo_pdf.data)
        if nombre_pdf:
            for a in tarea.archivos:
                if a.tipo_archivo == 'pdf':
                    db.session.delete(a)
            archivo = Archivo(nombre_original=form.archivo_pdf.data.filename, ruta_guardada=nombre_pdf, tipo_archivo='pdf', tamano=tamano, tarea_id=tarea.id)
            db.session.add(archivo)
            
        if form.archivo_url.data:
            for a in tarea.archivos:
                if a.tipo_archivo == 'url':
                    db.session.delete(a)
            archivo_url = Archivo(nombre_original='Enlace Externo', ruta_guardada=form.archivo_url.data, tipo_archivo='url', tarea_id=tarea.id)
            db.session.add(archivo_url)

        db.session.commit()
        flash('Tarea actualizada correctamente.', 'success')
        return redirect(url_for('tasks.index'))
    
    return render_template('tasks/editar_tarea.html', form=form, tarea=tarea)

@bp.route('/eliminar_tarea/<int:id>', methods=['POST'])
@login_required
def eliminar_tarea(id):
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)
    tarea = Tarea.query.get_or_404(id)
    db.session.delete(tarea)
    db.session.commit()
    flash('Tarea eliminada permanentemente.', 'success')
    return redirect(url_for('tasks.index'))

@bp.route('/extender/<int:id>', methods=['GET', 'POST'])
@login_required
def extender_plazo(id):
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)
    tarea = Tarea.query.get_or_404(id)
    form = ExtenderPlazoForm()
    
    if form.validate_on_submit():
        tarea.fecha_limite_rezago = form.nueva_fecha.data
        tarea.estado_id = 2
        db.session.commit()
        
        estudiantes = User.query.join(Inscripcion).filter(Inscripcion.curso_id == tarea.curso_id, User.role_id == 1).all()
        for est in estudiantes:
            noti = Notificacion(usuario_id=est.id, mensaje=f"Plazo extendido para: {tarea.titulo}")
            db.session.add(noti)
        db.session.commit()
        
        flash('Rezago habilitado.', 'success')
        return redirect(url_for('tasks.index'))
    return render_template('tasks/extender.html', form=form, tarea=tarea)

@bp.route('/entregar/<int:id>', methods=['GET', 'POST'])
@login_required
def entregar(id):
    if current_user.role.nombre != 'estudiante':
        abort(403)
        
    tarea = Tarea.query.get_or_404(id)
    ahora = datetime.now()
    
    if tarea.metodo_evaluacion == 'directa':
        flash('Esta evaluación es calificada directamente por el docente.', 'danger')
        return redirect(url_for('tasks.index'))
    
    if not tarea.fecha_limite_rezago and ahora > tarea.fecha_entrega:
        flash('El plazo de entrega ha vencido.', 'danger')
        return redirect(url_for('tasks.index'))
        
    if tarea.fecha_limite_rezago and ahora > tarea.fecha_limite_rezago:
        flash('El plazo de rezago también ha vencido.', 'danger')
        return redirect(url_for('tasks.index'))

    entrega_existente = Entrega.query.filter_by(tarea_id=id, usuario_id=current_user.id).first()
    if entrega_existente:
        flash('Ya has entregado esta tarea.', 'warning')
        return redirect(url_for('tasks.index'))

    form = EntregaForm()
    if form.validate_on_submit():
        es_rezago = ahora > tarea.fecha_entrega
        nueva_entrega = Entrega(tarea_id=id, usuario_id=current_user.id, comentario=form.comentario.data, es_rezagado=es_rezago)
        db.session.add(nueva_entrega)
        db.session.commit()

        nombre_pdf, tamano = guardar_archivo_fisico(form.archivo_pdf.data)
        if nombre_pdf:
            archivo = Archivo(nombre_original=form.archivo_pdf.data.filename, ruta_guardada=nombre_pdf, tipo_archivo='pdf', tamano=tamano, entrega_id=nueva_entrega.id)
            db.session.add(archivo)
            
        if form.archivo_url.data:
            archivo_url = Archivo(nombre_original='Enlace Externo', ruta_guardada=form.archivo_url.data, tipo_archivo='url', entrega_id=nueva_entrega.id)
            db.session.add(archivo_url)

        noti = Notificacion(usuario_id=tarea.creador_id, mensaje=f"El alumno {current_user.username} entregó: {tarea.titulo}")
        db.session.add(noti)
        db.session.commit()
        
        flash('Tarea entregada.', 'success')
        return redirect(url_for('tasks.index'))
        
    return render_template('tasks/entregar.html', form=form, tarea=tarea)

@bp.route('/cancelar_entrega/<int:id>', methods=['POST'])
@login_required
def cancelar_entrega(id):
    if current_user.role.nombre != 'estudiante':
        abort(403)
        
    tarea = Tarea.query.get_or_404(id)
    ahora = datetime.now()
    
    if not tarea.fecha_limite_rezago and ahora > tarea.fecha_entrega:
        flash('El plazo ha vencido. No puedes cancelar la entrega.', 'danger')
        return redirect(url_for('tasks.index'))
        
    if tarea.fecha_limite_rezago and ahora > tarea.fecha_limite_rezago:
        flash('El plazo de rezago ha vencido. No puedes cancelar la entrega.', 'danger')
        return redirect(url_for('tasks.index'))

    entrega = Entrega.query.filter_by(tarea_id=id, usuario_id=current_user.id).first()
    if entrega:
        db.session.delete(entrega)
        db.session.commit()
        flash('Entrega cancelada.', 'success')
        
    return redirect(url_for('tasks.index'))

@bp.route('/calificar/<int:entrega_id>', methods=['GET', 'POST'])
@login_required
def calificar(entrega_id):
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)
    entrega = Entrega.query.get_or_404(entrega_id)
    form = CalificarForm(obj=entrega)
    
    nota_max = 10
    if entrega.tarea.tipo == 'PRACTICA':
        nota_max = 5
    elif entrega.tarea.tipo == 'EXAMEN':
        nota_max = 25
        
    form.nota_final.label.text = f'Calificación (sobre {nota_max})'
    
    if form.validate_on_submit():
        if form.nota_final.data > nota_max:
            flash(f'La nota máxima para este tipo es {nota_max}', 'danger')
            return render_template('tasks/calificar.html', form=form, entrega=entrega, nota_max=nota_max)
            
        entrega.nota_final = form.nota_final.data
        entrega.feedback = form.feedback.data
        db.session.commit()
        
        noti = Notificacion(usuario_id=entrega.usuario_id, mensaje=f"Tu {entrega.tarea.tipo.lower()} '{entrega.tarea.titulo}' fue calificada con {entrega.nota_final}/{nota_max}.")
        db.session.add(noti)
        db.session.commit()
        
        flash('Calificación guardada', 'success')
        return redirect(url_for('tasks.index'))
    return render_template('tasks/calificar.html', form=form, entrega=entrega, nota_max=nota_max)

@bp.route('/calificar_directa/<int:tarea_id>/<int:alumno_id>', methods=['GET', 'POST'])
@login_required
def calificar_directa(tarea_id, alumno_id):
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)
    
    tarea = Tarea.query.get_or_404(tarea_id)
    alumno = User.query.get_or_404(alumno_id)
    
    entrega = Entrega.query.filter_by(tarea_id=tarea_id, usuario_id=alumno_id).first()
    if not entrega:
        entrega = Entrega(tarea_id=tarea_id, usuario_id=alumno_id, comentario="Evaluación directa")
        db.session.add(entrega)
        db.session.commit()

    form = CalificarForm(obj=entrega)
    nota_max = 25
    
    if form.validate_on_submit():
        if form.nota_final.data > nota_max:
            flash(f'La nota máxima para este tipo es {nota_max}', 'danger')
            return render_template('tasks/calificar.html', form=form, entrega=entrega, nota_max=nota_max)
            
        entrega.nota_final = form.nota_final.data
        entrega.feedback = form.feedback.data
        db.session.commit()
        
        noti = Notificacion(usuario_id=entrega.usuario_id, mensaje=f"Tu examen '{entrega.tarea.titulo}' fue calificado con {entrega.nota_final}/{nota_max}.")
        db.session.add(noti)
        db.session.commit()
        
        flash('Calificación guardada', 'success')
        return redirect(url_for('tasks.perfil_alumno', alumno_id=alumno_id))
    return render_template('tasks/calificar.html', form=form, entrega=entrega, nota_max=nota_max)

@bp.route('/api/eventos')
@login_required
def api_eventos():
    tareas = Tarea.query.all()
    eventos = []
    for t in tareas:
        color = '#ef4444' if t.estado_id == 2 else '#4f46e5'
        if current_user.role.nombre == 'estudiante':
            url_tarea = url_for('tasks.entregar', id=t.id)
        else:
            url_tarea = url_for('tasks.editar_tarea', id=t.id)
            
        eventos.append({
            'id': t.id, 
            'title': f"[{t.curso.nombre if t.curso else 'General'}] {t.titulo}", 
            'start': t.fecha_entrega.isoformat(), 
            'backgroundColor': color, 
            'borderColor': color, 
            'url': url_tarea
        })
    return jsonify(eventos)

@bp.route('/calendario')
@login_required
def calendario():
    return render_template('tasks/calendario.html')

@bp.route('/alumnos')
@login_required
def alumnos():
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)
        
    query = request.args.get('q', '')
    
    if current_user.role.nombre == 'docente':
        base_query = User.query.join(Inscripcion).filter(Inscripcion.curso_id == current_user.curso_id, User.role_id == 1)
    else:
        base_query = User.query.filter_by(role_id=1)
        
    if query:
        base_query = base_query.filter(
            (User.ci.ilike(f'%{query}%')) |
            (User.nombres.ilike(f'%{query}%')) |
            (User.apellido_paterno.ilike(f'%{query}%')) |
            (User.apellido_materno.ilike(f'%{query}%'))
        )
        
    estudiantes = base_query.all()
    return render_template('tasks/alumnos.html', estudiantes=estudiantes, query=query)

@bp.route('/perfil_alumno/<int:alumno_id>')
@login_required
def perfil_alumno(alumno_id):
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)
        
    alumno = User.query.get_or_404(alumno_id)
    if current_user.role.nombre == 'docente' and alumno.id not in [i.usuario_id for i in Inscripcion.query.filter_by(curso_id=current_user.curso_id).all()]:
        abort(403)

    if current_user.role.nombre == 'docente':
        tareas = Tarea.query.filter_by(curso_id=current_user.curso_id).order_by(Tarea.trimestre, Tarea.fecha_entrega).all()
    else:
        tareas = Tarea.query.all()
        
    entregas_alumno = {e.tarea_id: e for e in alumno.entregas}
    
    puntajes = calcular_puntajes_alumno(tareas, entregas_alumno)
    total_final = puntajes['1']['total'] + puntajes['2']['total'] + puntajes['3']['total']
    
    detalles = {'1': [], '2': [], '3': []}
    for t in tareas:
        e = entregas_alumno.get(t.id)
        nota = e.nota_final if e else None
        extra = e.puntos_extra if e else 0.0
        
        puntaje = 0.0
        if nota is not None:
            if t.tipo == 'TAREA':
                puntaje = (nota / 10) * 3.33
            elif t.tipo == 'PRACTICA':
                puntaje = nota
            elif t.tipo == 'EXAMEN':
                puntaje = nota
        
        detalles[str(t.trimestre)].append({'tarea': t, 'nota': nota, 'puntaje': puntaje, 'extra': extra})

    return render_template('tasks/perfil_alumno.html', alumno=alumno, detalles=detalles, total_final=total_final)

@bp.route('/perfil_alumno/<int:alumno_id>/puntos_extra', methods=['POST'])
@login_required
def puntos_extra(alumno_id):
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)
        
    alumno = User.query.get_or_404(alumno_id)
    trimestre = request.form.get('trimestre')
    puntos = float(request.form.get('puntos', 0))
    
    # Calcular cuánto espacio le queda al alumno en ese trimestre
    if current_user.role.nombre == 'docente':
        tareas = Tarea.query.filter_by(curso_id=current_user.curso_id).all()
    else:
        tareas = Tarea.query.all()
        
    entregas_alumno = {e.tarea_id: e for e in alumno.entregas}
    puntajes = calcular_puntajes_alumno(tareas, entregas_alumno)
    
    # El espacio máximo disponible es la diferencia entre el límite (30/30/40) y su nota actual sin extras
    limite = 30.0 if trimestre in ['1', '2'] else 40.0
    nota_actual = puntajes[trimestre]['tarea'] + puntajes[trimestre]['practica'] + puntajes[trimestre]['examen']
    espacio_disponible = limite - nota_actual
    
    if puntos > espacio_disponible:
        flash(f'No puedes añadir {puntos} puntos extra. El límite del trimestre es {limite} y el alumno ya tiene {nota_actual:.2f}. Solo puedes añadir hasta {espacio_disponible:.2f} puntos.', 'danger')
        return redirect(url_for('tasks.perfil_alumno', alumno_id=alumno_id))

    entrega_extra = Entrega.query.join(Tarea).filter(
        Entrega.usuario_id == alumno_id,
        Tarea.titulo == f"PUNTOS EXTRA - TRIMESTRE {trimestre}"
    ).first()
    
    if entrega_extra:
        entrega_extra.puntos_extra = puntos
    else:
        tarea_extra = Tarea(
            titulo=f"PUNTOS EXTRA - TRIMESTRE {trimestre}",
            tipo="EXTRA",
            trimestre=int(trimestre),
            fecha_entrega=datetime.now(),
            curso_id=current_user.curso_id if current_user.curso_id else 1,
            creador_id=current_user.id
        )
        db.session.add(tarea_extra)
        db.session.commit()
        
        entrega_extra = Entrega(tarea_id=tarea_extra.id, usuario_id=alumno_id, puntos_extra=puntos)
        db.session.add(entrega_extra)
    
    db.session.commit()
    flash('Puntos extra añadidos correctamente.', 'success')
    return redirect(url_for('tasks.perfil_alumno', alumno_id=alumno_id))

@bp.route('/mis_calificaciones')
@login_required
def mis_calificaciones():
    if current_user.role.nombre != 'estudiante':
        abort(403)
        
    tareas = Tarea.query.join(Inscripcion, Inscripcion.curso_id == Tarea.curso_id).filter(
        Inscripcion.usuario_id == current_user.id
    ).order_by(Tarea.trimestre, Tarea.fecha_entrega).all()
    
    entregas_alumno = {e.tarea_id: e for e in current_user.entregas}
    
    puntajes = calcular_puntajes_alumno(tareas, entregas_alumno)
    total_final = puntajes['1']['total'] + puntajes['2']['total'] + puntajes['3']['total']
    
    detalles = {'1': [], '2': [], '3': []}
    for t in tareas:
        e = entregas_alumno.get(t.id)
        nota = e.nota_final if e else None
        extra = e.puntos_extra if e else 0.0
        
        puntaje = 0.0
        if nota is not None:
            if t.tipo == 'TAREA':
                puntaje = (nota / 10) * 3.33
            elif t.tipo == 'PRACTICA':
                puntaje = nota
            elif t.tipo == 'EXAMEN':
                puntaje = nota
        
        detalles[str(t.trimestre)].append({'tarea': t, 'nota': nota, 'puntaje': puntaje, 'extra': extra})

    return render_template('tasks/mis_calificaciones.html', detalles=detalles, total_final=total_final)

@bp.route('/panel-docente')
@login_required
def panel_docente():
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)
    
    if current_user.role.nombre == 'docente':
        total_alumnos = User.query.join(Inscripcion).filter(Inscripcion.curso_id == current_user.curso_id, User.role_id == 1).count()
        tareas = Tarea.query.filter_by(creador_id=current_user.id).all()
    else:
        total_alumnos = User.query.filter_by(role_id=1).count()
        tareas = Tarea.query.all()

    total_tareas = len(tareas)
    total_entregas = 0
    entregas_pendientes_calificar = 0
    labels_tareas = []
    data_entregas = []
    data_faltantes = []
    
    for t in tareas:
        cant_entregas = len(t.entregas)
        faltantes = max(0, total_alumnos - cant_entregas)
        
        total_entregas += cant_entregas
        labels_tareas.append(t.titulo[:15] + '...' if len(t.titulo) > 15 else t.titulo)
        data_entregas.append(cant_entregas)
        data_faltantes.append(faltantes)
        
        for e in t.entregas:
            if e.nota_final is None:
                entregas_pendientes_calificar += 1

    total_posibles = total_alumnos * total_tareas
    porcentaje_entregas = int((total_entregas / total_posibles) * 100) if total_posibles > 0 else 0

    return render_template('tasks/panel_docente.html', total_alumnos=total_alumnos, total_tareas=total_tareas, total_entregas=total_entregas, pendientes=entregas_pendientes_calificar, porcentaje_entregas=porcentaje_entregas, labels_tareas=labels_tareas, data_entregas=data_entregas, data_faltantes=data_faltantes)

@bp.route('/notificaciones')
@login_required
def notificaciones():
    mis_notificaciones = Notificacion.query.filter_by(usuario_id=current_user.id).order_by(Notificacion.fecha.desc()).all()
    for n in mis_notificaciones:
        n.leido = True
    db.session.commit()
    return render_template('tasks/notificaciones.html', notificaciones=mis_notificaciones)

@bp.route('/generar_pdf_alumnos')
@login_required
def generar_pdf_alumnos():
    if current_user.role.nombre not in ['docente', 'admin']:
        abort(403)

    curso_id = request.args.get('curso_id')
    
    if current_user.role.nombre == 'docente':
        curso = current_user.curso
        estudiantes = User.query.join(Inscripcion).filter(Inscripcion.curso_id == curso.id, User.role_id == 1).all()
        docente = current_user
    else:
        if curso_id:
            curso = Curso.query.get(curso_id)
            estudiantes = User.query.join(Inscripcion).filter(Inscripcion.curso_id == curso.id, User.role_id == 1).all()
            docente = User.query.filter_by(curso_id=curso_id, role_id=2).first()
            if not docente:
                docente = current_user
        else:
            cursos = Curso.query.all()
            return render_template('tasks/seleccionar_curso_pdf.html', cursos=cursos)

    if not curso:
        flash('No tienes una materia asignada para generar el PDF.', 'danger')
        return redirect(url_for('tasks.index'))

    tareas = Tarea.query.filter_by(curso_id=curso.id).order_by(Tarea.trimestre, Tarea.fecha_entrega).all()
    
    datos = []
    for est in estudiantes:
        entregas = {e.tarea_id: e for e in est.entregas}
        puntajes = calcular_puntajes_alumno(tareas, entregas)
        
        total_final = puntajes['1']['total'] + puntajes['2']['total'] + puntajes['3']['total']
        
        datos.append({'alumno': est, 'puntajes': puntajes, 'total_final': total_final})

    html = render_template('tasks/pdf_alumnos.html', curso=curso, datos=datos, docente=docente, now=datetime.now())
    
    pdf = HTML(string=html).write_pdf()
    
    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'inline; filename=Lista_{curso.nombre}.pdf'
    return response