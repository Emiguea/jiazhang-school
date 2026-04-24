from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from sqlalchemy import CheckConstraint
from app import db, login_manager

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    ROLE_ADMIN = 'admin'
    ROLE_TEACHER = 'teacher'
    ROLE_PARENT = 'parent'
    VALID_ROLES = [ROLE_ADMIN, ROLE_TEACHER, ROLE_PARENT]
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(512), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=ROLE_PARENT)
    email = db.Column(db.String(120), unique=True, nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    parent = db.relationship('Parent', backref='user', uselist=False, lazy=True)
    teacher = db.relationship('Teacher', backref='user', uselist=False, lazy=True)
    admin = db.relationship('Admin', backref='user', uselist=False, lazy=True)
    
    __table_args__ = (
        CheckConstraint(f"role IN ('{ROLE_ADMIN}', '{ROLE_TEACHER}', '{ROLE_PARENT}')", name='check_role_valid'),
    )
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    @classmethod
    def is_valid_role(cls, role):
        return role in cls.VALID_ROLES
    
    def is_admin(self):
        return self.role == self.ROLE_ADMIN
    
    def is_teacher(self):
        return self.role == self.ROLE_TEACHER
    
    def is_parent(self):
        return self.role == self.ROLE_PARENT
    
    def __repr__(self):
        return f'<User {self.username}>'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class School(db.Model):
    __tablename__ = 'schools'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(200))
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    classes = db.relationship('Class', backref='school', lazy=True)
    teachers = db.relationship('Teacher', backref='school', lazy=True)

class Class(db.Model):
    __tablename__ = 'classes'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    grade = db.Column(db.String(20), nullable=False)
    school_id = db.Column(db.Integer, db.ForeignKey('schools.id'), nullable=False)
    head_teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=True)
    
    students = db.relationship('Student', backref='class_info', lazy=True)
    
    def __repr__(self):
        return f'<Class {self.grade}{self.name}>'

class Teacher(db.Model):
    __tablename__ = 'teachers'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    name = db.Column(db.String(50), nullable=False)
    gender = db.Column(db.String(10))
    phone = db.Column(db.String(20))
    school_id = db.Column(db.Integer, db.ForeignKey('schools.id'), nullable=False)
    is_head_teacher = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    class_managed = db.relationship('Class', backref='head_teacher', foreign_keys='Class.head_teacher_id', lazy=True)
    performances = db.relationship('Performance', backref='teacher', lazy=True)
    messages_sent = db.relationship('Message', backref='sender_teacher', foreign_keys='Message.sender_teacher_id', lazy=True)

class Parent(db.Model):
    __tablename__ = 'parents'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    name = db.Column(db.String(50), nullable=False)
    gender = db.Column(db.String(10))
    phone = db.Column(db.String(20))
    relation_to_student = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    students = db.relationship('Student', secondary='parent_student', backref='parents', lazy=True)
    messages_sent = db.relationship('Message', backref='sender_parent', foreign_keys='Message.sender_parent_id', lazy=True)

class Student(db.Model):
    __tablename__ = 'students'
    
    id = db.Column(db.Integer, primary_key=True)
    student_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(50), nullable=False)
    gender = db.Column(db.String(10))
    birth_date = db.Column(db.Date)
    class_id = db.Column(db.Integer, db.ForeignKey('classes.id'), nullable=False)
    address = db.Column(db.String(200))
    nationality = db.Column(db.String(50))
    id_card = db.Column(db.String(20), unique=True, nullable=True)
    enrollment_date = db.Column(db.Date, default=datetime.utcnow().date())
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    attendances = db.relationship('Attendance', backref='student', lazy=True, order_by='Attendance.date.desc()')
    grades = db.relationship('Grade', backref='student', lazy=True, order_by='Grade.exam_date.desc()')
    performances = db.relationship('Performance', backref='student', lazy=True, order_by='Performance.record_date.desc()')
    messages_received = db.relationship('Message', backref='student', lazy=True, order_by='Message.created_at.desc()')
    
    def __repr__(self):
        return f'<Student {self.student_number} - {self.name}>'

parent_student = db.Table('parent_student',
    db.Column('parent_id', db.Integer, db.ForeignKey('parents.id'), primary_key=True),
    db.Column('student_id', db.Integer, db.ForeignKey('students.id'), primary_key=True)
)

class Attendance(db.Model):
    __tablename__ = 'attendances'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, index=True)
    arrival_time = db.Column(db.Time)
    departure_time = db.Column(db.Time)
    status = db.Column(db.String(20), default='present')
    notes = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('student_id', 'date'),)

class Grade(db.Model):
    __tablename__ = 'grades'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    subject = db.Column(db.String(50), nullable=False)
    exam_name = db.Column(db.String(100), nullable=False)
    score = db.Column(db.Float, nullable=False)
    full_score = db.Column(db.Float, default=100)
    exam_date = db.Column(db.Date, nullable=False, index=True)
    ranking = db.Column(db.Integer)
    notes = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Performance(db.Model):
    __tablename__ = 'performances'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False)
    record_date = db.Column(db.Date, nullable=False, index=True)
    subject = db.Column(db.String(50))
    category = db.Column(db.String(50))
    content = db.Column(db.Text, nullable=False)
    rating = db.Column(db.String(20))
    is_public = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Message(db.Model):
    __tablename__ = 'messages'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    sender_parent_id = db.Column(db.Integer, db.ForeignKey('parents.id'), nullable=True)
    sender_teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=True)
    receiver_type = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

class Admin(db.Model):
    __tablename__ = 'admins'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
