from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app.auth import auth
from app.models import User, Role, Member
from app import db
from datetime import datetime

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember', False)
        
        user = User.query.filter_by(username=username).first()
        
        if user is None or not user.verify_password(password):
            flash('用户名或密码错误', 'danger')
            return redirect(url_for('auth.login'))
        
        if not user.is_active:
            flash('账户已被禁用，请联系管理员', 'warning')
            return redirect(url_for('auth.login'))
        
        login_user(user, remember=remember)
        next_page = request.args.get('next')
        if not next_page or not next_page.startswith('/'):
            next_page = url_for('main.dashboard')
        
        flash(f'欢迎回来，{user.username}！', 'success')
        return redirect(next_page)
    
    return render_template('auth/login.html')

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('您已成功登出', 'info')
    return redirect(url_for('auth.login'))

@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        email = request.form.get('email')
        phone = request.form.get('phone')
        name = request.form.get('name')
        
        # 验证输入
        if password != confirm_password:
            flash('两次输入的密码不一致', 'danger')
            return redirect(url_for('auth.register'))
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在，请选择其他用户名', 'danger')
            return redirect(url_for('auth.register'))
        
        # 获取普通党员角色
        member_role = Role.query.filter_by(name='member').first()
        if not member_role:
            flash('系统配置错误，请联系管理员', 'danger')
            return redirect(url_for('auth.register'))
        
        # 创建用户
        user = User(
            username=username,
            email=email,
            phone=phone,
            role_id=member_role.id
        )
        user.password = password
        
        try:
            db.session.add(user)
            db.session.commit()
            
            # 创建党员信息
            member = Member(
                user_id=user.id,
                name=name or username
            )
            db.session.add(member)
            db.session.commit()
            
            flash('注册成功！请使用您的用户名和密码登录', 'success')
            return redirect(url_for('auth.login'))
        except Exception as e:
            db.session.rollback()
            flash(f'注册失败: {str(e)}', 'danger')
            return redirect(url_for('auth.register'))
    
    return render_template('auth/register.html')

@auth.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        if not current_user.verify_password(current_password):
            flash('当前密码错误', 'danger')
            return redirect(url_for('auth.change_password'))
        
        if new_password != confirm_password:
            flash('两次输入的新密码不一致', 'danger')
            return redirect(url_for('auth.change_password'))
        
        current_user.password = new_password
        db.session.commit()
        
        flash('密码修改成功', 'success')
        return redirect(url_for('main.profile'))
    
    return render_template('auth/change_password.html')

@auth.route('/forgot_password')
def forgot_password():
    # 后续实现密码重置功能
    flash('密码重置功能开发中，请联系管理员', 'info')
    return redirect(url_for('auth.login'))
