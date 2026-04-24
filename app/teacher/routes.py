from flask import render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from datetime import datetime, date, time
from app import db
from app.teacher import teacher
from app.models import Teacher, Class, Student, Attendance, Performance, Grade, Message, Parent
from functools import wraps

def teacher_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role != 'teacher':
            flash('您没有权限访问此页面。', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@teacher.route('/dashboard')
@login_required
@teacher_required
def dashboard():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    if not teacher:
        flash('教师信息未找到。', 'danger')
        return redirect(url_for('main.index'))
    
    my_classes = Class.query.filter_by(head_teacher_id=teacher.id).all()
    
    student_count = 0
    for cls in my_classes:
        student_count += Student.query.filter_by(class_id=cls.id).count()
    
    today = date.today()
    today_attendances = []
    for cls in my_classes:
        students = Student.query.filter_by(class_id=cls.id).all()
        for student in students:
            attendance = Attendance.query.filter_by(
                student_id=student.id,
                date=today
            ).first()
            today_attendances.append({
                'student': student,
                'attendance': attendance
            })
    
    recent_performances = Performance.query.filter_by(
        teacher_id=teacher.id
    ).order_by(Performance.record_date.desc()).limit(10).all()
    
    unread_messages = Message.query.filter_by(
        receiver_type='teacher',
        is_read=False
    ).count()
    
    return render_template('teacher/dashboard.html',
                           teacher=teacher,
                           my_classes=my_classes,
                           student_count=student_count,
                           today_attendances=today_attendances,
                           recent_performances=recent_performances,
                           unread_messages=unread_messages,
                           today=today)

@teacher.route('/class/<int:class_id>')
@login_required
@teacher_required
def class_detail(class_id):
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    cls = Class.query.get_or_404(class_id)
    
    if cls.head_teacher_id != teacher.id and not teacher.is_head_teacher:
        flash('您没有权限访问此班级。', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    students = Student.query.filter_by(class_id=class_id).all()
    
    return render_template('teacher/class_detail.html',
                           class_obj=cls,
                           students=students)

@teacher.route('/attendance', methods=['GET', 'POST'])
@login_required
@teacher_required
def attendance():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    my_classes = Class.query.filter_by(head_teacher_id=teacher.id).all()
    
    if request.method == 'POST':
        class_id = request.form.get('class_id')
        date_str = request.form.get('date')
        
        try:
            attendance_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            attendance_date = date.today()
        
        students = Student.query.filter_by(class_id=class_id).all()
        
        for student in students:
            arrival_time_str = request.form.get(f'arrival_{student.id}')
            departure_time_str = request.form.get(f'departure_{student.id}')
            status = request.form.get(f'status_{student.id}', 'present')
            notes = request.form.get(f'notes_{student.id}')
            
            arrival_time = None
            if arrival_time_str:
                try:
                    arrival_time = datetime.strptime(arrival_time_str, '%H:%M').time()
                except ValueError:
                    pass
            
            departure_time = None
            if departure_time_str:
                try:
                    departure_time = datetime.strptime(departure_time_str, '%H:%M').time()
                except ValueError:
                    pass
            
            existing = Attendance.query.filter_by(
                student_id=student.id,
                date=attendance_date
            ).first()
            
            if existing:
                existing.arrival_time = arrival_time
                existing.departure_time = departure_time
                existing.status = status
                existing.notes = notes
            else:
                attendance = Attendance(
                    student_id=student.id,
                    date=attendance_date,
                    arrival_time=arrival_time,
                    departure_time=departure_time,
                    status=status,
                    notes=notes
                )
                db.session.add(attendance)
        
        db.session.commit()
        flash('考勤记录已保存！', 'success')
        return redirect(url_for('teacher.attendance_history', class_id=class_id))
    
    class_id = request.args.get('class_id', type=int)
    date_str = request.args.get('date', date.today().strftime('%Y-%m-%d'))
    
    selected_class = None
    students = []
    existing_attendances = {}
    
    if class_id:
        selected_class = Class.query.get(class_id)
        if selected_class:
            try:
                attendance_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                attendance_date = date.today()
            
            students = Student.query.filter_by(class_id=class_id).all()
            
            for student in students:
                attendance = Attendance.query.filter_by(
                    student_id=student.id,
                    date=attendance_date
                ).first()
                if attendance:
                    existing_attendances[student.id] = attendance
    
    return render_template('teacher/attendance.html',
                           my_classes=my_classes,
                           selected_class=selected_class,
                           students=students,
                           existing_attendances=existing_attendances,
                           date_str=date_str)

@teacher.route('/attendance/<int:class_id>/history')
@login_required
@teacher_required
def attendance_history(class_id):
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    cls = Class.query.get_or_404(class_id)
    
    page = request.args.get('page', 1, type=int)
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    students = Student.query.filter_by(class_id=class_id).all()
    student_ids = [s.id for s in students]
    
    query = Attendance.query.filter(Attendance.student_id.in_(student_ids))
    
    if start_date:
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d').date()
            query = query.filter(Attendance.date >= start)
        except ValueError:
            pass
    
    if end_date:
        try:
            end = datetime.strptime(end_date, '%Y-%m-%d').date()
            query = query.filter(Attendance.date <= end)
        except ValueError:
            pass
    
    pagination = query.order_by(Attendance.date.desc()).paginate(
        page=page, per_page=30, error_out=False
    )
    attendances = pagination.items
    
    attendance_by_date = {}
    for attendance in attendances:
        if attendance.date not in attendance_by_date:
            attendance_by_date[attendance.date] = []
        attendance_by_date[attendance.date].append(attendance)
    
    return render_template('teacher/attendance_history.html',
                           class_obj=cls,
                           attendance_by_date=attendance_by_date,
                           pagination=pagination,
                           start_date=start_date,
                           end_date=end_date)

@teacher.route('/performance', methods=['GET', 'POST'])
@login_required
@teacher_required
def performance():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    my_classes = Class.query.filter_by(head_teacher_id=teacher.id).all()
    
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        record_date_str = request.form.get('record_date')
        subject = request.form.get('subject')
        category = request.form.get('category')
        content = request.form.get('content')
        rating = request.form.get('rating')
        is_public = request.form.get('is_public') == 'on'
        
        if not all([student_id, content]):
            flash('请填写必要信息。', 'danger')
            return redirect(url_for('teacher.performance'))
        
        try:
            record_date = datetime.strptime(record_date_str, '%Y-%m-%d').date()
        except ValueError:
            record_date = date.today()
        
        performance = Performance(
            student_id=student_id,
            teacher_id=teacher.id,
            record_date=record_date,
            subject=subject,
            category=category,
            content=content,
            rating=rating,
            is_public=is_public
        )
        
        db.session.add(performance)
        db.session.commit()
        
        flash('课堂表现记录已保存！', 'success')
        return redirect(url_for('teacher.performance_list'))
    
    class_id = request.args.get('class_id', type=int)
    students = []
    
    if class_id:
        students = Student.query.filter_by(class_id=class_id).all()
    
    return render_template('teacher/performance_form.html',
                           my_classes=my_classes,
                           students=students,
                           class_id=class_id)

@teacher.route('/performance/list')
@login_required
@teacher_required
def performance_list():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    
    page = request.args.get('page', 1, type=int)
    student_id = request.args.get('student_id', type=int)
    
    query = Performance.query.filter_by(teacher_id=teacher.id)
    
    if student_id:
        query = query.filter_by(student_id=student_id)
    
    pagination = query.order_by(Performance.record_date.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    performances = pagination.items
    
    return render_template('teacher/performance_list.html',
                           performances=performances,
                           pagination=pagination,
                           student_id=student_id)

@teacher.route('/grade', methods=['GET', 'POST'])
@login_required
@teacher_required
def grade():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    my_classes = Class.query.filter_by(head_teacher_id=teacher.id).all()
    
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        subject = request.form.get('subject')
        exam_name = request.form.get('exam_name')
        score = request.form.get('score')
        full_score = request.form.get('full_score', '100')
        exam_date_str = request.form.get('exam_date')
        ranking = request.form.get('ranking')
        notes = request.form.get('notes')
        
        if not all([student_id, subject, exam_name, score]):
            flash('请填写必要信息。', 'danger')
            return redirect(url_for('teacher.grade'))
        
        try:
            score_float = float(score)
            full_score_float = float(full_score)
        except ValueError:
            flash('分数格式错误。', 'danger')
            return redirect(url_for('teacher.grade'))
        
        try:
            exam_date = datetime.strptime(exam_date_str, '%Y-%m-%d').date()
        except ValueError:
            exam_date = date.today()
        
        ranking_int = None
        if ranking:
            try:
                ranking_int = int(ranking)
            except ValueError:
                pass
        
        grade = Grade(
            student_id=student_id,
            subject=subject,
            exam_name=exam_name,
            score=score_float,
            full_score=full_score_float,
            exam_date=exam_date,
            ranking=ranking_int,
            notes=notes
        )
        
        db.session.add(grade)
        db.session.commit()
        
        flash('成绩记录已保存！', 'success')
        return redirect(url_for('teacher.grade_list'))
    
    class_id = request.args.get('class_id', type=int)
    students = []
    
    if class_id:
        students = Student.query.filter_by(class_id=class_id).all()
    
    return render_template('teacher/grade_form.html',
                           my_classes=my_classes,
                           students=students,
                           class_id=class_id)

@teacher.route('/grade/list')
@login_required
@teacher_required
def grade_list():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    my_classes = Class.query.filter_by(head_teacher_id=teacher.id).all()
    
    page = request.args.get('page', 1, type=int)
    class_id = request.args.get('class_id', type=int)
    subject = request.args.get('subject', '')
    
    student_ids = []
    if class_id:
        students = Student.query.filter_by(class_id=class_id).all()
        student_ids = [s.id for s in students]
    else:
        for cls in my_classes:
            students = Student.query.filter_by(class_id=cls.id).all()
            student_ids.extend([s.id for s in students])
    
    query = Grade.query.filter(Grade.student_id.in_(student_ids))
    
    if subject:
        query = query.filter(Grade.subject == subject)
    
    pagination = query.order_by(Grade.exam_date.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    grades = pagination.items
    
    subjects = db.session.query(Grade.subject).filter(
        Grade.student_id.in_(student_ids)
    ).distinct().all()
    subjects = [s[0] for s in subjects]
    
    return render_template('teacher/grade_list.html',
                           grades=grades,
                           pagination=pagination,
                           my_classes=my_classes,
                           class_id=class_id,
                           subjects=subjects,
                           current_subject=subject)

@teacher.route('/messages')
@login_required
@teacher_required
def messages():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    
    page = request.args.get('page', 1, type=int)
    unread_only = request.args.get('unread_only', '', type=str)
    
    query = Message.query.filter_by(receiver_type='teacher')
    
    if unread_only == '1':
        query = query.filter_by(is_read=False)
    
    pagination = query.order_by(Message.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    messages = pagination.items
    
    return render_template('teacher/messages.html',
                           messages=messages,
                           pagination=pagination,
                           unread_only=unread_only)

@teacher.route('/messages/<int:message_id>')
@login_required
@teacher_required
def message_detail(message_id):
    message = Message.query.get_or_404(message_id)
    
    if not message.is_read:
        message.is_read = True
        db.session.commit()
    
    return render_template('teacher/message_detail.html', message=message)

@teacher.route('/messages/send', methods=['GET', 'POST'])
@login_required
@teacher_required
def send_message():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    my_classes = Class.query.filter_by(head_teacher_id=teacher.id).all()
    
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        title = request.form.get('title')
        content = request.form.get('content')
        
        if not all([student_id, title, content]):
            flash('请填写完整信息。', 'danger')
            return redirect(url_for('teacher.send_message'))
        
        message = Message(
            student_id=student_id,
            sender_teacher_id=teacher.id,
            receiver_type='parent',
            title=title,
            content=content
        )
        
        db.session.add(message)
        db.session.commit()
        
        flash('消息发送成功！', 'success')
        return redirect(url_for('teacher.messages'))
    
    class_id = request.args.get('class_id', type=int)
    students = []
    
    if class_id:
        students = Student.query.filter_by(class_id=class_id).all()
    
    return render_template('teacher/send_message.html',
                           my_classes=my_classes,
                           students=students,
                           class_id=class_id)
