from flask import render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.archive import archive
from app.models import Student, Parent, Teacher, Class, School, parent_student, User
from functools import wraps

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin':
            flash('您没有权限访问此页面。', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

def teacher_or_admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role not in ['teacher', 'admin']:
            flash('您没有权限访问此页面。', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@archive.route('/students')
@login_required
@teacher_or_admin_required
def student_list():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    
    query = Student.query
    if search:
        query = query.filter(
            (Student.name.contains(search)) |
            (Student.student_number.contains(search))
        )
    
    pagination = query.order_by(Student.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    students = pagination.items
    
    return render_template('archive/student_list.html',
                           students=students,
                           pagination=pagination,
                           search=search)

@archive.route('/students/add', methods=['GET', 'POST'])
@login_required
@teacher_or_admin_required
def student_add():
    classes = Class.query.all()
    
    if request.method == 'POST':
        student_number = request.form.get('student_number')
        name = request.form.get('name')
        gender = request.form.get('gender')
        birth_date_str = request.form.get('birth_date')
        class_id = request.form.get('class_id')
        address = request.form.get('address')
        nationality = request.form.get('nationality')
        id_card = request.form.get('id_card')
        
        if Student.query.filter_by(student_number=student_number).first():
            flash('学号已存在。', 'danger')
            return redirect(url_for('archive.student_add'))
        
        if id_card and Student.query.filter_by(id_card=id_card).first():
            flash('身份证号已存在。', 'danger')
            return redirect(url_for('archive.student_add'))
        
        birth_date = None
        if birth_date_str:
            try:
                birth_date = datetime.strptime(birth_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        student = Student(
            student_number=student_number,
            name=name,
            gender=gender,
            birth_date=birth_date,
            class_id=class_id,
            address=address,
            nationality=nationality,
            id_card=id_card
        )
        
        db.session.add(student)
        db.session.commit()
        
        flash('学生信息添加成功！', 'success')
        return redirect(url_for('archive.student_detail', student_id=student.id))
    
    return render_template('archive/student_form.html',
                           classes=classes,
                           student=None)

@archive.route('/students/<int:student_id>')
@login_required
def student_detail(student_id):
    student = Student.query.get_or_404(student_id)
    
    if current_user.role == 'parent':
        parent = Parent.query.filter_by(user_id=current_user.id).first()
        if parent and student not in parent.students:
            flash('您没有权限查看此学生信息。', 'danger')
            return redirect(url_for('main.index'))
    
    recent_grades = student.grades[:10]
    recent_performances = student.performances[:10]
    recent_attendances = student.attendances[:10]
    
    return render_template('archive/student_detail.html',
                           student=student,
                           recent_grades=recent_grades,
                           recent_performances=recent_performances,
                           recent_attendances=recent_attendances)

@archive.route('/students/<int:student_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_or_admin_required
def student_edit(student_id):
    student = Student.query.get_or_404(student_id)
    classes = Class.query.all()
    
    if request.method == 'POST':
        new_student_number = request.form.get('student_number')
        if new_student_number != student.student_number:
            if Student.query.filter_by(student_number=new_student_number).first():
                flash('学号已存在。', 'danger')
                return redirect(url_for('archive.student_edit', student_id=student_id))
        
        student.student_number = new_student_number
        student.name = request.form.get('name')
        student.gender = request.form.get('gender')
        student.class_id = request.form.get('class_id')
        student.address = request.form.get('address')
        student.nationality = request.form.get('nationality')
        
        birth_date_str = request.form.get('birth_date')
        if birth_date_str:
            try:
                student.birth_date = datetime.strptime(birth_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        id_card = request.form.get('id_card')
        if id_card and id_card != student.id_card:
            if Student.query.filter_by(id_card=id_card).first():
                flash('身份证号已存在。', 'danger')
                return redirect(url_for('archive.student_edit', student_id=student_id))
            student.id_card = id_card
        
        db.session.commit()
        flash('学生信息更新成功！', 'success')
        return redirect(url_for('archive.student_detail', student_id=student.id))
    
    return render_template('archive/student_form.html',
                           classes=classes,
                           student=student)

@archive.route('/students/<int:student_id>/link-parent', methods=['POST'])
@login_required
@teacher_or_admin_required
def link_parent(student_id):
    student = Student.query.get_or_404(student_id)
    parent_id = request.form.get('parent_id')
    
    parent = Parent.query.get(parent_id)
    if parent:
        if student not in parent.students:
            parent.students.append(student)
            db.session.commit()
            flash('家长与学生关联成功！', 'success')
        else:
            flash('该家长已与该学生关联。', 'info')
    else:
        flash('家长不存在。', 'danger')
    
    return redirect(url_for('archive.student_detail', student_id=student_id))

@archive.route('/parents')
@login_required
@teacher_or_admin_required
def parent_list():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    
    query = Parent.query
    if search:
        query = query.filter(
            (Parent.name.contains(search)) |
            (Parent.phone.contains(search))
        )
    
    pagination = query.order_by(Parent.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    parents = pagination.items
    
    return render_template('archive/parent_list.html',
                           parents=parents,
                           pagination=pagination,
                           search=search)

@archive.route('/parents/<int:parent_id>')
@login_required
@teacher_or_admin_required
def parent_detail(parent_id):
    parent = Parent.query.get_or_404(parent_id)
    return render_template('archive/parent_detail.html', parent=parent)

@archive.route('/teachers')
@login_required
@admin_required
def teacher_list():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    
    query = Teacher.query
    if search:
        query = query.filter(
            (Teacher.name.contains(search)) |
            (Teacher.phone.contains(search))
        )
    
    pagination = query.order_by(Teacher.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    teachers = pagination.items
    
    return render_template('archive/teacher_list.html',
                           teachers=teachers,
                           pagination=pagination,
                           search=search)

@archive.route('/classes')
@login_required
@teacher_or_admin_required
def class_list():
    classes = Class.query.order_by(Class.grade, Class.name).all()
    return render_template('archive/class_list.html', classes=classes)

@archive.route('/classes/add', methods=['GET', 'POST'])
@login_required
@admin_required
def class_add():
    schools = School.query.all()
    teachers = Teacher.query.all()
    
    if request.method == 'POST':
        name = request.form.get('name')
        grade = request.form.get('grade')
        school_id = request.form.get('school_id')
        head_teacher_id = request.form.get('head_teacher_id') or None
        
        cls = Class(
            name=name,
            grade=grade,
            school_id=school_id,
            head_teacher_id=head_teacher_id
        )
        
        db.session.add(cls)
        db.session.commit()
        
        if head_teacher_id:
            teacher = Teacher.query.get(head_teacher_id)
            if teacher:
                teacher.is_head_teacher = True
                db.session.commit()
        
        flash('班级添加成功！', 'success')
        return redirect(url_for('archive.class_list'))
    
    return render_template('archive/class_form.html',
                           schools=schools,
                           teachers=teachers,
                           class_obj=None)

@archive.route('/classes/<int:class_id>')
@login_required
@teacher_or_admin_required
def class_detail(class_id):
    cls = Class.query.get_or_404(class_id)
    students = Student.query.filter_by(class_id=class_id).all()
    return render_template('archive/class_detail.html',
                           class_obj=cls,
                           students=students)
