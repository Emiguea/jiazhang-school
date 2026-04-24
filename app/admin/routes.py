from flask import render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.admin import admin
from app.models import User, Parent, Teacher, Admin, School, Class, Student, Attendance, Grade, Performance, Message
from functools import wraps

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin':
            flash('您没有权限访问此页面。', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@admin.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_users = User.query.count()
    total_students = Student.query.count()
    total_parents = Parent.query.count()
    total_teachers = Teacher.query.count()
    total_classes = Class.query.count()
    total_schools = School.query.count()
    
    today = datetime.utcnow().date()
    today_messages = Message.query.filter(
        db.func.date(Message.created_at) == today
    ).count()
    
    recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
    recent_messages = Message.query.order_by(Message.created_at.desc()).limit(10).all()
    
    return render_template('admin/dashboard.html',
                           total_users=total_users,
                           total_students=total_students,
                           total_parents=total_parents,
                           total_teachers=total_teachers,
                           total_classes=total_classes,
                           total_schools=total_schools,
                           today_messages=today_messages,
                           recent_users=recent_users,
                           recent_messages=recent_messages)

@admin.route('/users')
@login_required
@admin_required
def user_list():
    page = request.args.get('page', 1, type=int)
    role = request.args.get('role', '')
    search = request.args.get('search', '')
    
    query = User.query
    
    if role:
        query = query.filter_by(role=role)
    
    if search:
        query = query.filter(
            (User.username.contains(search)) |
            (User.email.contains(search)) |
            (User.phone.contains(search))
        )
    
    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    users = pagination.items
    
    return render_template('admin/user_list.html',
                           users=users,
                           pagination=pagination,
                           role=role,
                           search=search)

@admin.route('/users/<int:user_id>')
@login_required
@admin_required
def user_detail(user_id):
    user = User.query.get_or_404(user_id)
    
    parent = Parent.query.filter_by(user_id=user.id).first()
    teacher = Teacher.query.filter_by(user_id=user.id).first()
    admin_info = Admin.query.filter_by(user_id=user.id).first()
    
    return render_template('admin/user_detail.html',
                           user=user,
                           parent=parent,
                           teacher=teacher,
                           admin=admin_info)

@admin.route('/users/<int:user_id>/toggle-status', methods=['POST'])
@login_required
@admin_required
def toggle_user_status(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin':
        flash('不能禁用管理员账户。', 'danger')
        return redirect(url_for('admin.user_detail', user_id=user_id))
    
    user.is_active = not user.is_active
    db.session.commit()
    
    status = '启用' if user.is_active else '禁用'
    flash(f'用户已{status}。', 'success')
    return redirect(url_for('admin.user_detail', user_id=user_id))

@admin.route('/users/<int:user_id>/change-role', methods=['POST'])
@login_required
@admin_required
def change_user_role(user_id):
    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role')
    
    if new_role not in ['parent', 'teacher', 'admin']:
        flash('无效的角色。', 'danger')
        return redirect(url_for('admin.user_detail', user_id=user_id))
    
    if user.role == 'admin' and User.query.filter_by(role='admin').count() <= 1 and new_role != 'admin':
        flash('至少需要保留一个管理员。', 'danger')
        return redirect(url_for('admin.user_detail', user_id=user_id))
    
    old_role = user.role
    user.role = new_role
    
    if old_role == 'teacher' and new_role != 'teacher':
        teacher = Teacher.query.filter_by(user_id=user.id).first()
        if teacher:
            classes = Class.query.filter_by(head_teacher_id=teacher.id).all()
            for cls in classes:
                cls.head_teacher_id = None
    
    db.session.commit()
    flash('用户角色已更新。', 'success')
    return redirect(url_for('admin.user_detail', user_id=user_id))

@admin.route('/schools')
@login_required
@admin_required
def school_list():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    
    query = School.query
    
    if search:
        query = query.filter(School.name.contains(search))
    
    pagination = query.order_by(School.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    schools = pagination.items
    
    return render_template('admin/school_list.html',
                           schools=schools,
                           pagination=pagination,
                           search=search)

@admin.route('/schools/add', methods=['GET', 'POST'])
@login_required
@admin_required
def school_add():
    if request.method == 'POST':
        name = request.form.get('name')
        address = request.form.get('address')
        phone = request.form.get('phone')
        
        if not name:
            flash('学校名称不能为空。', 'danger')
            return redirect(url_for('admin.school_add'))
        
        school = School(
            name=name,
            address=address,
            phone=phone
        )
        
        db.session.add(school)
        db.session.commit()
        
        flash('学校添加成功！', 'success')
        return redirect(url_for('admin.school_list'))
    
    return render_template('admin/school_form.html', school=None)

@admin.route('/schools/<int:school_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def school_edit(school_id):
    school = School.query.get_or_404(school_id)
    
    if request.method == 'POST':
        school.name = request.form.get('name')
        school.address = request.form.get('address')
        school.phone = request.form.get('phone')
        
        db.session.commit()
        flash('学校信息已更新。', 'success')
        return redirect(url_for('admin.school_list'))
    
    return render_template('admin/school_form.html', school=school)

@admin.route('/classes')
@login_required
@admin_required
def class_list():
    page = request.args.get('page', 1, type=int)
    school_id = request.args.get('school_id', type=int)
    search = request.args.get('search', '')
    
    query = Class.query
    
    if school_id:
        query = query.filter_by(school_id=school_id)
    
    if search:
        query = query.filter(
            (Class.name.contains(search)) |
            (Class.grade.contains(search))
        )
    
    pagination = query.order_by(Class.grade, Class.name).paginate(
        page=page, per_page=20, error_out=False
    )
    classes = pagination.items
    schools = School.query.all()
    
    return render_template('admin/class_list.html',
                           classes=classes,
                           pagination=pagination,
                           schools=schools,
                           school_id=school_id,
                           search=search)

@admin.route('/classes/<int:class_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def class_edit(class_id):
    cls = Class.query.get_or_404(class_id)
    schools = School.query.all()
    teachers = Teacher.query.all()
    
    if request.method == 'POST':
        cls.name = request.form.get('name')
        cls.grade = request.form.get('grade')
        cls.school_id = request.form.get('school_id')
        
        head_teacher_id = request.form.get('head_teacher_id')
        if head_teacher_id:
            cls.head_teacher_id = head_teacher_id
            teacher = Teacher.query.get(head_teacher_id)
            if teacher:
                teacher.is_head_teacher = True
        else:
            old_teacher = Teacher.query.get(cls.head_teacher_id)
            if old_teacher:
                has_other_classes = Class.query.filter_by(head_teacher_id=old_teacher.id).count() > 1
                if not has_other_classes:
                    old_teacher.is_head_teacher = False
            cls.head_teacher_id = None
        
        db.session.commit()
        flash('班级信息已更新。', 'success')
        return redirect(url_for('admin.class_list'))
    
    return render_template('admin/class_form.html',
                           class_obj=cls,
                           schools=schools,
                           teachers=teachers)

@admin.route('/teachers/pending')
@login_required
@admin_required
def pending_teachers():
    teachers = Teacher.query.all()
    pending_teachers = []
    
    for teacher in teachers:
        user = User.query.get(teacher.user_id)
        if user and user.is_active:
            pending_teachers.append({
                'teacher': teacher,
                'user': user
            })
    
    return render_template('admin/pending_teachers.html',
                           pending_teachers=pending_teachers)

@admin.route('/system-info')
@login_required
@admin_required
def system_info():
    from flask import current_app
    
    db_stats = {
        'users': User.query.count(),
        'students': Student.query.count(),
        'parents': Parent.query.count(),
        'teachers': Teacher.query.count(),
        'classes': Class.query.count(),
        'schools': School.query.count(),
        'attendances': Attendance.query.count(),
        'grades': Grade.query.count(),
        'performances': Performance.query.count(),
        'messages': Message.query.count()
    }
    
    return render_template('admin/system_info.html',
                           db_stats=db_stats,
                           config=current_app.config)
