from app import create_app, db
from app.models import Role, User, Member

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'User': User, 'Role': Role, 'Member': Member}

if __name__ == '__main__':
    print("="*60)
    print("党建活动管理系统")
    print("="*60)
    print("\n启动选项:")
    print("  1. 启动开发服务器")
    print("  2. 初始化数据库（首次运行）")
    print("  3. 退出")
    
    choice = input("\n请选择 [1-3]: ").strip()
    
    if choice == '2':
        print("\n正在初始化数据库...")
        with app.app_context():
            db.create_all()
            
            roles = [
                {'name': 'admin', 'description': '系统管理员'},
                {'name': 'secretary', 'description': '支部书记'},
                {'name': 'member', 'description': '普通党员'}
            ]
            
            for role_data in roles:
                if not Role.query.filter_by(name=role_data['name']).first():
                    role = Role(**role_data)
                    db.session.add(role)
                    print(f"  创建角色: {role_data['name']}")
            
            db.session.commit()
            print("\n数据库初始化完成!")
            print("\n请再次运行此脚本并选择'1'启动服务器。")
            
    elif choice == '1':
        print("\n正在启动开发服务器...")
        print("服务器地址: http://127.0.0.1:5000")
        print("按 Ctrl+C 停止服务器\n")
        app.run(debug=True, host='0.0.0.0', port=5000)
    else:
        print("\n已退出。")
