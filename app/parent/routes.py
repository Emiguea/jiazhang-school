from flask import render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from datetime import datetime, date
from app import db
from app.parent import parent
from app.models import Parent, Student, Attendance, Grade, Performance, Message, Teacher
from functools import wraps

def parent_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role != 'parent':
            flash('您没有权限访问此页面。', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@parent.route('/dashboard')
@login_required
@parent_required
def dashboard():
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    if not parent:
        flash('家长信息未找到。', 'danger')
        return redirect(url_for('main.index'))
    
    students = parent.students
    today = date.today()
    
    student_info = []
    for student in students:
        today_attendance = Attendance.query.filter_by(
            student_id=student.id,
            date=today
        ).first()
        
        recent_grades = Grade.query.filter_by(
            student_id=student.id
        ).order_by(Grade.exam_date.desc()).limit(5).all()
        
        recent_performances = Performance.query.filter_by(
            student_id=student.id,
            is_public=True
        ).order_by(Performance.record_date.desc()).limit(5).all()
        
        unread_messages = Message.query.filter_by(
            student_id=student.id,
            is_read=False,
            receiver_type='parent'
        ).count()
        
        student_info.append({
            'student': student,
            'today_attendance': today_attendance,
            'recent_grades': recent_grades,
            'recent_performances': recent_performances,
            'unread_messages': unread_messages
        })
    
    return render_template('parent/dashboard.html',
                           students=students,
                           student_info=student_info,
                           today=today)

@parent.route('/student/<int:student_id>')
@login_required
@parent_required
def student_overview(student_id):
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    student = Student.query.get_or_404(student_id)
    
    if student not in parent.students:
        flash('您没有权限查看此学生信息。', 'danger')
        return redirect(url_for('parent.dashboard'))
    
    today = date.today()
    today_attendance = Attendance.query.filter_by(
        student_id=student.id,
        date=today
    ).first()
    
    recent_grades = Grade.query.filter_by(
        student_id=student.id
    ).order_by(Grade.exam_date.desc()).limit(10).all()
    
    recent_performances = Performance.query.filter_by(
        student_id=student.id,
        is_public=True
    ).order_by(Performance.record_date.desc()).limit(10).all()
    
    return render_template('parent/student_overview.html',
                           student=student,
                           today_attendance=today_attendance,
                           recent_grades=recent_grades,
                           recent_performances=recent_performances)

@parent.route('/student/<int:student_id>/attendance')
@login_required
@parent_required
def student_attendance(student_id):
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    student = Student.query.get_or_404(student_id)
    
    if student not in parent.students:
        flash('您没有权限查看此学生信息。', 'danger')
        return redirect(url_for('parent.dashboard'))
    
    page = request.args.get('page', 1, type=int)
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    query = Attendance.query.filter_by(student_id=student.id)
    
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
    
    return render_template('parent/attendance.html',
                           student=student,
                           attendances=attendances,
                           pagination=pagination,
                           start_date=start_date,
                           end_date=end_date)

@parent.route('/student/<int:student_id>/grades')
@login_required
@parent_required
def student_grades(student_id):
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    student = Student.query.get_or_404(student_id)
    
    if student not in parent.students:
        flash('您没有权限查看此学生信息。', 'danger')
        return redirect(url_for('parent.dashboard'))
    
    page = request.args.get('page', 1, type=int)
    subject = request.args.get('subject', '')
    
    query = Grade.query.filter_by(student_id=student.id)
    
    if subject:
        query = query.filter(Grade.subject == subject)
    
    pagination = query.order_by(Grade.exam_date.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    grades = pagination.items
    
    subjects = db.session.query(Grade.subject).filter_by(
        student_id=student.id
    ).distinct().all()
    subjects = [s[0] for s in subjects]
    
    return render_template('parent/grades.html',
                           student=student,
                           grades=grades,
                           pagination=pagination,
                           subjects=subjects,
                           current_subject=subject)

@parent.route('/student/<int:student_id>/performances')
@login_required
@parent_required
def student_performances(student_id):
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    student = Student.query.get_or_404(student_id)
    
    if student not in parent.students:
        flash('您没有权限查看此学生信息。', 'danger')
        return redirect(url_for('parent.dashboard'))
    
    page = request.args.get('page', 1, type=int)
    
    query = Performance.query.filter_by(
        student_id=student.id,
        is_public=True
    )
    
    pagination = query.order_by(Performance.record_date.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    performances = pagination.items
    
    return render_template('parent/performances.html',
                           student=student,
                           performances=performances,
                           pagination=pagination)

@parent.route('/messages')
@login_required
@parent_required
def messages():
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    students = parent.students
    
    student_ids = [s.id for s in students]
    
    page = request.args.get('page', 1, type=int)
    unread_only = request.args.get('unread_only', '', type=str)
    
    query = Message.query.filter(Message.student_id.in_(student_ids))
    
    if unread_only == '1':
        query = query.filter_by(is_read=False)
    
    pagination = query.order_by(Message.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    messages = pagination.items
    
    return render_template('parent/messages.html',
                           messages=messages,
                           pagination=pagination,
                           unread_only=unread_only)

@parent.route('/messages/<int:message_id>')
@login_required
@parent_required
def message_detail(message_id):
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    message = Message.query.get_or_404(message_id)
    
    student_ids = [s.id for s in parent.students]
    if message.student_id not in student_ids:
        flash('您没有权限查看此消息。', 'danger')
        return redirect(url_for('parent.messages'))
    
    if not message.is_read:
        message.is_read = True
        db.session.commit()
    
    return render_template('parent/message_detail.html', message=message)

@parent.route('/messages/send', methods=['GET', 'POST'])
@login_required
@parent_required
def send_message():
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    students = parent.students
    
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        title = request.form.get('title')
        content = request.form.get('content')
        
        if not all([student_id, title, content]):
            flash('请填写完整信息。', 'danger')
            return redirect(url_for('parent.send_message'))
        
        message = Message(
            student_id=student_id,
            sender_parent_id=parent.id,
            receiver_type='teacher',
            title=title,
            content=content
        )
        
        db.session.add(message)
        db.session.commit()
        
        flash('消息发送成功！', 'success')
        return redirect(url_for('parent.messages'))
    
    teachers = []
    for student in students:
        cls = student.class_info
        if cls and cls.head_teacher:
            teachers.append({
                'student': student,
                'teacher': cls.head_teacher
            })
    
    return render_template('parent/send_message.html',
                           students=students,
                           teachers=teachers)
