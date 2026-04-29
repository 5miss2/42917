from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.main import main
from app.models import Activity, Score, Registration, Checkin, LearningRecord, Report, Member
from app import db
from datetime import datetime, timedelta

@main.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return render_template('index.html')

@main.route('/dashboard')
@login_required
def dashboard():
    today = datetime.utcnow().date()
    week_ago = today - timedelta(days=7)
    
    # 获取统计数据
    user_scores = Score.get_total_score(current_user.id)
    
    # 获取即将开始的活动
    upcoming_activities = Activity.query.filter(
        Activity.status == 'published',
        Activity.start_time > datetime.utcnow()
    ).order_by(Activity.start_time.asc()).limit(5).all()
    
    # 获取已报名的活动
    my_registrations = Registration.query.filter_by(
        user_id=current_user.id,
        status='registered'
    ).order_by(Registration.registered_at.desc()).limit(5).all()
    
    # 获取最近的签到记录
    recent_checkins = Checkin.query.filter_by(
        user_id=current_user.id
    ).order_by(Checkin.checkin_time.desc()).limit(5).all()
    
    # 获取最近的学习记录
    recent_learnings = LearningRecord.query.filter_by(
        user_id=current_user.id
    ).order_by(LearningRecord.created_at.desc()).limit(5).all()
    
    # 获取最近的思想汇报
    recent_reports = Report.query.filter_by(
        user_id=current_user.id
    ).order_by(Report.created_at.desc()).limit(5).all()
    
    # 管理员/支部书记专属统计
    admin_stats = {}
    if current_user.has_role('admin') or current_user.has_role('secretary'):
        admin_stats = {
            'total_members': Member.query.filter_by(is_active=True).count(),
            'total_activities': Activity.query.filter_by(status='published').count(),
            'pending_reports': Report.query.filter_by(status='submitted').count(),
            'pending_learnings': LearningRecord.query.filter_by(status='pending').count()
        }
    
    return render_template(
        'dashboard.html',
        user_scores=user_scores,
        upcoming_activities=upcoming_activities,
        my_registrations=my_registrations,
        recent_checkins=recent_checkins,
        recent_learnings=recent_learnings,
        recent_reports=recent_reports,
        admin_stats=admin_stats,
        today=today
    )

@main.route('/profile')
@login_required
def profile():
    member = Member.query.filter_by(user_id=current_user.id).first()
    total_score = Score.get_total_score(current_user.id)
    return render_template('profile.html', member=member, total_score=total_score)

@main.route('/notifications')
@login_required
def notifications():
    # 后续实现通知功能
    return render_template('notifications.html')
