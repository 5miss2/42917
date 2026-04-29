from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from functools import wraps
from app.activities import activities
from app.models import Activity, Registration, Checkin, Score, Member
from app import db
from datetime import datetime
from random import randint

def admin_or_secretary_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not (current_user.has_role('admin') or current_user.has_role('secretary')):
            flash('您没有权限访问此页面', 'danger')
            return redirect(url_for('main.dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@activities.route('/')
@login_required
def list():
    status = request.args.get('status', '')
    search = request.args.get('search', '')
    
    query = Activity.query
    
    if search:
        query = query.filter(
            db.or_(
                Activity.title.contains(search),
                Activity.description.contains(search),
                Activity.location.contains(search)
            )
        )
    
    if status:
        if status == 'upcoming':
            query = query.filter(Activity.status == 'published', Activity.start_time > datetime.utcnow())
        elif status == 'ongoing':
            now = datetime.utcnow()
            query = query.filter(Activity.status == 'published', Activity.start_time <= now, Activity.end_time >= now)
        elif status == 'completed':
            query = query.filter(Activity.status == 'published', Activity.end_time < datetime.utcnow())
        elif status == 'draft':
            query = query.filter(Activity.status == 'draft')
        elif status == 'cancelled':
            query = query.filter(Activity.status == 'cancelled')
    
    activities_list = query.order_by(Activity.start_time.desc()).all()
    
    # 获取用户已报名的活动ID
    registered_ids = []
    if current_user.is_authenticated:
        registered = Registration.query.filter_by(user_id=current_user.id, status='registered').all()
        registered_ids = [r.activity_id for r in registered]
    
    return render_template(
        'activities/list.html',
        activities=activities_list,
        status=status,
        search=search,
        registered_ids=registered_ids,
        now=datetime.utcnow()
    )

@activities.route('/<int:activity_id>')
@login_required
def detail(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    registration = Registration.query.filter_by(
        user_id=current_user.id,
        activity_id=activity_id
    ).first()
    checkin = Checkin.query.filter_by(
        user_id=current_user.id,
        activity_id=activity_id
    ).first()
    
    registrations = Registration.query.filter_by(
        activity_id=activity_id,
        status='registered'
    ).all()
    
    checkins = Checkin.query.filter_by(
        activity_id=activity_id
    ).all()
    
    return render_template(
        'activities/detail.html',
        activity=activity,
        registration=registration,
        checkin=checkin,
        registrations=registrations,
        checkins=checkins,
        now=datetime.utcnow()
    )

@activities.route('/create', methods=['GET', 'POST'])
@login_required
@admin_or_secretary_required
def create():
    if request.method == 'POST':
        try:
            start_time = datetime.strptime(request.form.get('start_time'), '%Y-%m-%dT%H:%M')
            end_time = datetime.strptime(request.form.get('end_time'), '%Y-%m-%dT%H:%M')
            
            registration_deadline = None
            if request.form.get('registration_deadline'):
                registration_deadline = datetime.strptime(
                    request.form.get('registration_deadline'), 
                    '%Y-%m-%dT%H:%M'
                )
            
            max_participants = request.form.get('max_participants')
            if max_participants:
                max_participants = int(max_participants)
            else:
                max_participants = None
            
            activity = Activity(
                title=request.form.get('title'),
                description=request.form.get('description'),
                activity_type=request.form.get('activity_type'),
                location=request.form.get('location'),
                start_time=start_time,
                end_time=end_time,
                registration_deadline=registration_deadline,
                max_participants=max_participants,
                organizer_id=current_user.id,
                status=request.form.get('status', 'draft')
            )
            
            db.session.add(activity)
            db.session.commit()
            
            flash('活动创建成功', 'success')
            return redirect(url_for('activities.detail', activity_id=activity.id))
        except Exception as e:
            db.session.rollback()
            flash(f'创建失败: {str(e)}', 'danger')
    
    return render_template('activities/create.html')

@activities.route('/<int:activity_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_or_secretary_required
def edit(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    
    if request.method == 'POST':
        try:
            activity.title = request.form.get('title', activity.title)
            activity.description = request.form.get('description', activity.description)
            activity.activity_type = request.form.get('activity_type')
            activity.location = request.form.get('location')
            
            start_time = request.form.get('start_time')
            if start_time:
                activity.start_time = datetime.strptime(start_time, '%Y-%m-%dT%H:%M')
            
            end_time = request.form.get('end_time')
            if end_time:
                activity.end_time = datetime.strptime(end_time, '%Y-%m-%dT%H:%M')
            
            registration_deadline = request.form.get('registration_deadline')
            if registration_deadline:
                activity.registration_deadline = datetime.strptime(registration_deadline, '%Y-%m-%dT%H:%M')
            
            max_participants = request.form.get('max_participants')
            if max_participants:
                activity.max_participants = int(max_participants)
            
            activity.status = request.form.get('status', activity.status)
            
            db.session.commit()
            flash('活动更新成功', 'success')
            return redirect(url_for('activities.detail', activity_id=activity.id))
        except Exception as e:
            db.session.rollback()
            flash(f'更新失败: {str(e)}', 'danger')
    
    return render_template('activities/edit.html', activity=activity)

@activities.route('/<int:activity_id>/register', methods=['POST'])
@login_required
def register(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    
    # 检查是否已报名
    existing = Registration.query.filter_by(
        user_id=current_user.id,
        activity_id=activity_id
    ).first()
    
    if existing:
        if existing.status == 'cancelled':
            existing.status = 'registered'
            db.session.commit()
            flash('报名成功', 'success')
        else:
            flash('您已报名此活动', 'warning')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    # 检查报名是否开放
    if not activity.is_registration_open():
        flash('此活动报名已结束或未开放', 'danger')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    # 检查名额
    available = activity.get_available_spots()
    if available is not None and available <= 0:
        flash('此活动名额已满', 'danger')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    registration = Registration(
        user_id=current_user.id,
        activity_id=activity_id
    )
    
    try:
        db.session.add(registration)
        db.session.commit()
        flash('报名成功', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'报名失败: {str(e)}', 'danger')
    
    return redirect(url_for('activities.detail', activity_id=activity_id))

@activities.route('/<int:activity_id>/cancel', methods=['POST'])
@login_required
def cancel_registration(activity_id):
    registration = Registration.query.filter_by(
        user_id=current_user.id,
        activity_id=activity_id
    ).first()
    
    if not registration:
        flash('您没有报名此活动', 'warning')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    activity = Activity.query.get_or_404(activity_id)
    
    # 检查活动是否已开始
    if activity.start_time <= datetime.utcnow():
        flash('活动已开始，无法取消报名', 'danger')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    registration.status = 'cancelled'
    
    try:
        db.session.commit()
        flash('已取消报名', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'取消失败: {str(e)}', 'danger')
    
    return redirect(url_for('activities.detail', activity_id=activity_id))

@activities.route('/<int:activity_id>/checkin', methods=['GET', 'POST'])
@login_required
def checkin(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    
    # 检查是否在活动时间内
    now = datetime.utcnow()
    if now < activity.start_time or now > activity.end_time:
        flash('不在活动时间范围内，无法签到', 'danger')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    # 检查是否已签到
    existing_checkin = Checkin.query.filter_by(
        user_id=current_user.id,
        activity_id=activity_id
    ).first()
    
    if existing_checkin:
        if existing_checkin.checkout_time:
            flash('您已完成签到和签退', 'info')
        else:
            flash('您已签到，请在活动结束后签退', 'info')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    # 检查是否已报名
    registration = Registration.query.filter_by(
        user_id=current_user.id,
        activity_id=activity_id,
        status='registered'
    ).first()
    
    if not registration:
        flash('您未报名此活动，无法签到', 'danger')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    if request.method == 'POST':
        latitude = request.form.get('latitude', type=float)
        longitude = request.form.get('longitude', type=float)
        
        checkin = Checkin(
            user_id=current_user.id,
            activity_id=activity_id,
            latitude=latitude,
            longitude=longitude
        )
        
        try:
            db.session.add(checkin)
            db.session.commit()
            flash('签到成功', 'success')
            return redirect(url_for('activities.detail', activity_id=activity_id))
        except Exception as e:
            db.session.rollback()
            flash(f'签到失败: {str(e)}', 'danger')
    
    return render_template('activities/checkin.html', activity=activity)

@activities.route('/<int:activity_id>/checkout', methods=['POST'])
@login_required
def checkout(activity_id):
    checkin = Checkin.query.filter_by(
        user_id=current_user.id,
        activity_id=activity_id
    ).first()
    
    if not checkin:
        flash('您还未签到', 'warning')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    if checkin.checkout_time:
        flash('您已签退', 'info')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
    checkin.checkout_time = datetime.utcnow()
    
    try:
        db.session.commit()
        
        # 计算活动时长并给予积分
        duration = checkin.get_duration()
        if duration and duration >= 30:
            points = min(int(duration / 30) * 5, 20)
            score = Score(
                user_id=current_user.id,
                score_type='activity_participation',
                points=points,
                description=f'参与活动: {checkin.activity.title}',
                reference_id=checkin.activity_id,
                reference_type='activity'
            )
            db.session.add(score)
            db.session.commit()
            flash(f'签退成功！获得{points}积分', 'success')
        else:
            flash('签退成功', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'签退失败: {str(e)}', 'danger')
    
    return redirect(url_for('activities.detail', activity_id=activity_id))

@activities.route('/<int:activity_id>/registrations')
@login_required
@admin_or_secretary_required
def registrations(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    registrations_list = Registration.query.filter_by(
        activity_id=activity_id
    ).order_by(Registration.registered_at.desc()).all()
    
    return render_template(
        'activities/registrations.html',
        activity=activity,
        registrations=registrations_list
    )

@activities.route('/<int:activity_id>/checkins')
@login_required
@admin_or_secretary_required
def checkins(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    checkins_list = Checkin.query.filter_by(
        activity_id=activity_id
    ).order_by(Checkin.checkin_time.desc()).all()
    
    return render_template(
        'activities/checkins.html',
        activity=activity,
        checkins=checkins_list
    )

@activities.route('/<int:activity_id>/publish', methods=['POST'])
@login_required
@admin_or_secretary_required
def publish(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    activity.status = 'published'
    
    try:
        db.session.commit()
        flash('活动已发布', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'发布失败: {str(e)}', 'danger')
    
    return redirect(url_for('activities.detail', activity_id=activity_id))

@activities.route('/<int:activity_id>/cancel_activity', methods=['POST'])
@login_required
@admin_or_secretary_required
def cancel_activity(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    activity.status = 'cancelled'
    
    try:
        db.session.commit()
        flash('活动已取消', 'warning')
    except Exception as e:
        db.session.rollback()
        flash(f'取消失败: {str(e)}', 'danger')
    
    return redirect(url_for('activities.detail', activity_id=activity_id))
