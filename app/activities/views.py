from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from functools import wraps
from app.activities import activities
from app.models import Activity, Registration, Checkin, Score, Member, User
from app import db
from datetime import datetime, timedelta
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
                status=request.form.get('status', 'draft'),
                checkin_early_minutes=int(request.form.get('checkin_early_minutes', 30)),
                checkin_late_minutes=int(request.form.get('checkin_late_minutes', 0)),
                checkin_radius=int(request.form.get('checkin_radius', 200)),
                require_checkin_code=request.form.get('require_checkin_code') == 'on',
                require_location=request.form.get('require_location') == 'on'
            )
            
            location_latitude = request.form.get('location_latitude')
            location_longitude = request.form.get('location_longitude')
            if location_latitude and location_longitude:
                activity.location_latitude = float(location_latitude)
                activity.location_longitude = float(location_longitude)
            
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
            activity.checkin_early_minutes = int(request.form.get('checkin_early_minutes', 30))
            activity.checkin_late_minutes = int(request.form.get('checkin_late_minutes', 0))
            activity.checkin_radius = int(request.form.get('checkin_radius', 200))
            activity.require_checkin_code = request.form.get('require_checkin_code') == 'on'
            activity.require_location = request.form.get('require_location') == 'on'
            
            location_latitude = request.form.get('location_latitude')
            location_longitude = request.form.get('location_longitude')
            if location_latitude and location_longitude:
                activity.location_latitude = float(location_latitude)
                activity.location_longitude = float(location_longitude)
            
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
    
    if not activity.get_registration_open():
        flash('此活动报名已结束或未开放', 'danger')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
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
    
    if not activity.is_checkin_time():
        early_minutes = activity.checkin_early_minutes or 30
        late_minutes = activity.checkin_late_minutes or 0
        flash(f'不在签到时间范围内。签到开放时间：活动开始前{early_minutes}分钟至活动结束后{late_minutes}分钟', 'danger')
        return redirect(url_for('activities.detail', activity_id=activity_id))
    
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
        checkin_code = request.form.get('checkin_code', '').strip()
        
        if activity.require_checkin_code:
            if not checkin_code:
                flash('此活动需要签到码，请输入签到码', 'warning')
                return render_template('activities/checkin.html', activity=activity)
            
            if not activity.is_checkin_code_valid(checkin_code):
                if activity.checkin_code_expires_at and datetime.utcnow() > activity.checkin_code_expires_at:
                    flash('签到码已过期，请联系管理员获取新的签到码', 'danger')
                else:
                    flash('签到码不正确，请重新输入', 'danger')
                return render_template('activities/checkin.html', activity=activity)
        
        if activity.require_location:
            if latitude is None or longitude is None:
                flash('此活动需要地理位置验证，请允许定位', 'danger')
                return render_template('activities/checkin.html', activity=activity)
            
            if not activity.is_location_valid(latitude, longitude):
                flash(f'您的位置不在签到范围内（签到范围：{activity.checkin_radius or 200}米）', 'danger')
                return render_template('activities/checkin.html', activity=activity)
        
        checkin_method = 'manual'
        if activity.require_checkin_code and checkin_code:
            checkin_method = 'code'
        elif activity.require_location and latitude:
            checkin_method = 'location'
        
        checkin = Checkin(
            user_id=current_user.id,
            activity_id=activity_id,
            latitude=latitude,
            longitude=longitude,
            checkin_method=checkin_method,
            checkin_code_used=checkin_code if checkin_code else None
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

@activities.route('/<int:activity_id>/generate_checkin_code', methods=['POST'])
@login_required
@admin_or_secretary_required
def generate_checkin_code(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    
    code_length = int(request.form.get('code_length', 6))
    expires_minutes = int(request.form.get('expires_minutes', 60))
    
    code = activity.generate_checkin_code(length=code_length, expires_minutes=expires_minutes)
    
    try:
        db.session.commit()
        flash(f'签到码已生成：{code}（有效期：{expires_minutes}分钟）', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'生成失败: {str(e)}', 'danger')
    
    return redirect(url_for('activities.detail', activity_id=activity_id))

@activities.route('/<int:activity_id>/admin_checkin', methods=['GET', 'POST'])
@login_required
@admin_or_secretary_required
def admin_checkin(activity_id):
    activity = Activity.query.get_or_404(activity_id)
    
    registrations = Registration.query.filter_by(
        activity_id=activity_id,
        status='registered'
    ).all()
    
    registered_user_ids = [r.user_id for r in registrations]
    checkins = Checkin.query.filter_by(activity_id=activity_id).all()
    checked_in_user_ids = [c.user_id for c in checkins]
    
    users_to_checkin = User.query.filter(
        User.id.in_(registered_user_ids),
        User.id.notin_(checked_in_user_ids)
    ).all()
    
    if request.method == 'POST':
        user_ids = request.form.getlist('user_ids')
        remarks = request.form.get('remarks', '')
        
        if not user_ids:
            flash('请选择要代签的用户', 'warning')
            return redirect(url_for('activities.admin_checkin', activity_id=activity_id))
        
        success_count = 0
        for user_id in user_ids:
            existing_checkin = Checkin.query.filter_by(
                user_id=user_id,
                activity_id=activity_id
            ).first()
            
            if not existing_checkin:
                checkin = Checkin(
                    user_id=user_id,
                    activity_id=activity_id,
                    checkin_method='admin',
                    created_by=current_user.id,
                    remarks=f'管理员代签: {remarks}' if remarks else '管理员代签'
                )
                db.session.add(checkin)
                success_count += 1
        
        try:
            db.session.commit()
            flash(f'成功为 {success_count} 名用户完成代签', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'代签失败: {str(e)}', 'danger')
        
        return redirect(url_for('activities.admin_checkin', activity_id=activity_id))
    
    return render_template(
        'activities/admin_checkin.html',
        activity=activity,
        users_to_checkin=users_to_checkin,
        checkins=checkins
    )

@activities.route('/<int:activity_id>/admin_checkout/<int:checkin_id>', methods=['POST'])
@login_required
@admin_or_secretary_required
def admin_checkout(activity_id, checkin_id):
    checkin = Checkin.query.get_or_404(checkin_id)
    
    if checkin.activity_id != activity_id:
        flash('操作无效', 'danger')
        return redirect(url_for('activities.checkins', activity_id=activity_id))
    
    if checkin.checkout_time:
        flash('该用户已签退', 'warning')
        return redirect(url_for('activities.checkins', activity_id=activity_id))
    
    checkin.checkout_time = datetime.utcnow()
    checkin.remarks = (checkin.remarks or '') + ' [管理员代签退]'
    
    try:
        db.session.commit()
        
        duration = checkin.get_duration()
        if duration and duration >= 30:
            points = min(int(duration / 30) * 5, 20)
            score = Score(
                user_id=checkin.user_id,
                score_type='activity_participation',
                points=points,
                description=f'参与活动: {checkin.activity.title}',
                reference_id=checkin.activity_id,
                reference_type='activity'
            )
            db.session.add(score)
            db.session.commit()
        
        flash('签退成功', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'签退失败: {str(e)}', 'danger')
    
    return redirect(url_for('activities.checkins', activity_id=activity_id))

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
    
    total_registrations = Registration.query.filter_by(
        activity_id=activity_id,
        status='registered'
    ).count()
    
    checked_in_count = len(checkins_list)
    checked_out_count = sum(1 for c in checkins_list if c.checkout_time)
    
    return render_template(
        'activities/checkins.html',
        activity=activity,
        checkins=checkins_list,
        total_registrations=total_registrations,
        checked_in_count=checked_in_count,
        checked_out_count=checked_out_count
    )

@activities.route('/checkin/stats')
@login_required
@admin_or_secretary_required
def checkin_stats():
    from datetime import datetime, timedelta
    
    days = request.args.get('days', 30, type=int)
    start_date = datetime.utcnow() - timedelta(days=days)
    
    activities = Activity.query.filter(
        Activity.start_time >= start_date
    ).order_by(Activity.start_time.desc()).all()
    
    stats = []
    for activity in activities:
        total_reg = Registration.query.filter_by(
            activity_id=activity.id,
            status='registered'
        ).count()
        
        checkins = Checkin.query.filter_by(activity_id=activity.id).all()
        checked_in = len(checkins)
        checked_out = sum(1 for c in checkins if c.checkout_time)
        
        checkin_rate = (checked_in / total_reg * 100) if total_reg > 0 else 0
        
        stats.append({
            'activity': activity,
            'total_registrations': total_reg,
            'checked_in': checked_in,
            'checked_out': checked_out,
            'checkin_rate': round(checkin_rate, 1)
        })
    
    return render_template(
        'activities/checkin_stats.html',
        stats=stats,
        days=days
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
