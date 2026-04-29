from app import create_app, db
from app.models import Role, User, Member, Activity
from datetime import datetime, timedelta

app = create_app()

with app.app_context():
    print("正在创建数据库表...")
    db.create_all()
    print("数据库表创建成功!")
    
    print("\n正在初始化角色数据...")
    
    roles = [
        {'name': 'admin', 'description': '系统管理员 - 拥有所有权限'},
        {'name': 'secretary', 'description': '支部书记 - 可管理活动、审核学习和汇报'},
        {'name': 'member', 'description': '普通党员 - 可参与活动、提交学习和汇报'}
    ]
    
    for role_data in roles:
        role = Role.query.filter_by(name=role_data['name']).first()
        if not role:
            role = Role(**role_data)
            db.session.add(role)
            print(f"  创建角色: {role_data['name']}")
        else:
            print(f"  角色已存在: {role_data['name']}")
    
    db.session.commit()
    
    print("\n正在初始化测试用户...")
    
    admin_role = Role.query.filter_by(name='admin').first()
    secretary_role = Role.query.filter_by(name='secretary').first()
    member_role = Role.query.filter_by(name='member').first()
    
    test_users = [
        {
            'username': 'admin',
            'password': 'admin123',
            'email': 'admin@example.com',
            'role': admin_role,
            'name': '张管理员',
            'gender': '男',
            'party_branch': '机关第一党支部'
        },
        {
            'username': 'secretary',
            'password': 'secretary123',
            'email': 'secretary@example.com',
            'role': secretary_role,
            'name': '李书记',
            'gender': '男',
            'party_branch': '机关第一党支部'
        },
        {
            'username': 'member',
            'password': 'member123',
            'email': 'member@example.com',
            'role': member_role,
            'name': '王党员',
            'gender': '男',
            'party_branch': '机关第一党支部'
        }
    ]
    
    for user_data in test_users:
        user = User.query.filter_by(username=user_data['username']).first()
        if not user:
            user = User(
                username=user_data['username'],
                email=user_data['email'],
                role_id=user_data['role'].id
            )
            user.password = user_data['password']
            db.session.add(user)
            db.session.commit()
            
            member = Member(
                user_id=user.id,
                name=user_data['name'],
                gender=user_data['gender'],
                party_branch=user_data['party_branch']
            )
            db.session.add(member)
            db.session.commit()
            
            print(f"  创建用户: {user_data['username']} / {user_data['name']}")
        else:
            print(f"  用户已存在: {user_data['username']}")
    
    print("\n正在初始化测试活动...")
    
    now = datetime.utcnow()
    
    test_activities = [
        {
            'title': '2024年第四季度党员大会',
            'description': '学习党的最新政策文件，讨论支部工作安排。',
            'activity_type': '党员大会',
            'location': '会议室A',
            'start_time': now + timedelta(days=2, hours=10),
            'end_time': now + timedelta(days=2, hours=12),
            'max_participants': 50,
            'require_checkin_code': True,
            'require_location': False,
            'checkin_early_minutes': 30,
            'checkin_late_minutes': 15,
            'status': 'published'
        },
        {
            'title': '党课学习：习近平新时代中国特色社会主义思想',
            'description': '深入学习领会习近平新时代中国特色社会主义思想的核心要义。',
            'activity_type': '党课',
            'location': '党建活动室',
            'start_time': now + timedelta(days=5, hours=14),
            'end_time': now + timedelta(days=5, hours=17),
            'max_participants': 30,
            'require_checkin_code': False,
            'require_location': True,
            'location_latitude': 39.9042,
            'location_longitude': 116.4074,
            'checkin_radius': 200,
            'checkin_early_minutes': 15,
            'checkin_late_minutes': 0,
            'status': 'published'
        },
        {
            'title': '主题党日活动：参观红色教育基地',
            'description': '组织党员前往红色教育基地参观学习，重温入党誓词。',
            'activity_type': '主题党日',
            'location': '市博物馆',
            'start_time': now + timedelta(days=7, hours=9),
            'end_time': now + timedelta(days=7, hours=16),
            'max_participants': 40,
            'require_checkin_code': True,
            'require_location': False,
            'checkin_early_minutes': 60,
            'checkin_late_minutes': 30,
            'status': 'published'
        }
    ]
    
    for activity_data in test_activities:
        existing_activity = Activity.query.filter_by(title=activity_data['title']).first()
        if not existing_activity:
            activity = Activity(**activity_data)
            db.session.add(activity)
            print(f"  创建活动: {activity_data['title']}")
        else:
            print(f"  活动已存在: {activity_data['title']}")
    
    db.session.commit()
    
    print("\n" + "="*50)
    print("数据库初始化完成!")
    print("="*50)
    print("\n测试账户:")
    print("  管理员: admin / admin123")
    print("  支部书记: secretary / secretary123")
    print("  普通党员: member / member123")
    print("\n系统已准备就绪，请启动Flask应用进行测试。")
