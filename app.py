from app import create_app, db
from app.models import User, Parent, Teacher, Admin, School, Class, Student, Attendance, Grade, Performance, Message
import os

app = create_app(os.getenv('FLASK_ENV') or 'default')

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Parent': Parent,
        'Teacher': Teacher,
        'Admin': Admin,
        'School': School,
        'Class': Class,
        'Student': Student,
        'Attendance': Attendance,
        'Grade': Grade,
        'Performance': Performance,
        'Message': Message
    }

@app.cli.command('init-db')
def init_db():
    db.create_all()
    print('数据库初始化完成！')

@app.cli.command('create-admin')
def create_admin():
    from app.models import User, Admin
    admin_user = User.query.filter_by(username='admin').first()
    if admin_user:
        print('管理员用户已存在！')
        return
    
    admin_user = User(
        username='admin',
        role='admin',
        email='admin@jiazhang.com'
    )
    admin_user.set_password('admin123')
    db.session.add(admin_user)
    db.session.commit()
    
    admin = Admin(
        user_id=admin_user.id,
        name='系统管理员',
        phone='13800138000'
    )
    db.session.add(admin)
    db.session.commit()
    
    print('管理员创建成功！')
    print('用户名: admin')
    print('密码: admin123')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
