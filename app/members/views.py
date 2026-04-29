from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from app.members import members
from app.models import Member, User, Role, Score
from app import db
from datetime import datetime

def admin_or_secretary_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not (current_user.has_role('admin') or current_user.has_role('secretary')):
            flash('您没有权限访问此页面', 'danger')
            return redirect(url_for('main.dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@members.route('/')
@login_required
def list():
    if current_user.has_role('admin') or current_user.has_role('secretary'):
        search = request.args.get('search', '')
        branch = request.args.get('branch', '')
        status = request.args.get('status', '')
        
        query = Member.query
        
        if search:
            query = query.filter(
                db.or_(
                    Member.name.contains(search),
                    Member.party_branch.contains(search)
                )
            )
        if branch:
            query = query.filter(Member.party_branch == branch)
        if status:
            query = query.filter(Member.is_active == (status == 'active'))
        
        members_list = query.order_by(Member.created_at.desc()).all()
        
        branches = db.session.query(Member.party_branch).distinct().all()
        branches = [b[0] for b in branches if b[0]]
        
        return render_template(
            'members/list.html',
            members=members_list,
            search=search,
            branch=branch,
            status=status,
            branches=branches
        )
    else:
        return redirect(url_for('members.view'))

@members.route('/view')
@login_required
def view():
    member = Member.query.filter_by(user_id=current_user.id).first()
    if not member:
        member = Member(
            user_id=current_user.id,
            name=current_user.username
        )
        db.session.add(member)
        db.session.commit()
    
    total_score = Score.get_total_score(current_user.id)
    return render_template('members/view.html', member=member, total_score=total_score)

@members.route('/edit', methods=['GET', 'POST'])
@login_required
def edit():
    member = Member.query.filter_by(user_id=current_user.id).first()
    if not member:
        member = Member(
            user_id=current_user.id,
            name=current_user.username
        )
    
    if request.method == 'POST':
        member.name = request.form.get('name', member.name)
        member.gender = request.form.get('gender')
        member.id_card = request.form.get('id_card')
        member.party_branch = request.form.get('party_branch')
        member.position = request.form.get('position')
        member.member_type = request.form.get('member_type')
        member.address = request.form.get('address')
        member.education = request.form.get('education')
        member.occupation = request.form.get('occupation')
        member.emergency_contact = request.form.get('emergency_contact')
        member.emergency_phone = request.form.get('emergency_phone')
        
        birth_date = request.form.get('birth_date')
        if birth_date:
            try:
                member.birth_date = datetime.strptime(birth_date, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        join_date = request.form.get('join_date')
        if join_date:
            try:
                member.join_date = datetime.strptime(join_date, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        current_user.phone = request.form.get('phone', current_user.phone)
        current_user.email = request.form.get('email', current_user.email)
        
        try:
            db.session.commit()
            flash('个人信息更新成功', 'success')
            return redirect(url_for('members.view'))
        except Exception as e:
            db.session.rollback()
            flash(f'更新失败: {str(e)}', 'danger')
    
    return render_template('members/edit.html', member=member)

@members.route('/<int:member_id>/detail')
@login_required
@admin_or_secretary_required
def detail(member_id):
    member = Member.query.get_or_404(member_id)
    user = User.query.get(member.user_id)
    total_score = Score.get_total_score(member.user_id)
    
    return render_template(
        'members/detail.html',
        member=member,
        user=user,
        total_score=total_score
    )

@members.route('/<int:member_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_or_secretary_required
def admin_edit(member_id):
    member = Member.query.get_or_404(member_id)
    user = User.query.get(member.user_id)
    
    if request.method == 'POST':
        member.name = request.form.get('name', member.name)
        member.gender = request.form.get('gender')
        member.id_card = request.form.get('id_card')
        member.party_branch = request.form.get('party_branch')
        member.position = request.form.get('position')
        member.member_type = request.form.get('member_type')
        member.address = request.form.get('address')
        member.education = request.form.get('education')
        member.occupation = request.form.get('occupation')
        member.is_active = request.form.get('is_active') == 'on'
        
        birth_date = request.form.get('birth_date')
        if birth_date:
            try:
                member.birth_date = datetime.strptime(birth_date, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        join_date = request.form.get('join_date')
        if join_date:
            try:
                member.join_date = datetime.strptime(join_date, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        user.phone = request.form.get('phone', user.phone)
        user.email = request.form.get('email', user.email)
        
        role_id = request.form.get('role_id')
        if role_id:
            user.role_id = int(role_id)
        
        try:
            db.session.commit()
            flash('党员信息更新成功', 'success')
            return redirect(url_for('members.detail', member_id=member.id))
        except Exception as e:
            db.session.rollback()
            flash(f'更新失败: {str(e)}', 'danger')
    
    roles = Role.query.all()
    return render_template('members/admin_edit.html', member=member, user=user, roles=roles)

@members.route('/create', methods=['GET', 'POST'])
@login_required
@admin_or_secretary_required
def create():
    roles = Role.query.all()
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        name = request.form.get('name')
        role_id = request.form.get('role_id')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(url_for('members.create'))
        
        try:
            user = User(
                username=username,
                email=request.form.get('email'),
                phone=request.form.get('phone'),
                role_id=int(role_id)
            )
            user.password = password
            db.session.add(user)
            db.session.commit()
            
            member = Member(
                user_id=user.id,
                name=name or username,
                gender=request.form.get('gender'),
                party_branch=request.form.get('party_branch'),
                position=request.form.get('position'),
                member_type=request.form.get('member_type')
            )
            db.session.add(member)
            db.session.commit()
            
            flash('党员创建成功', 'success')
            return redirect(url_for('members.detail', member_id=member.id))
        except Exception as e:
            db.session.rollback()
            flash(f'创建失败: {str(e)}', 'danger')
    
    return render_template('members/create.html', roles=roles)
