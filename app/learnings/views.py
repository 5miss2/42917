from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from app.learnings import learnings
from app.models import LearningRecord, Score, User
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

@learnings.route('/')
@login_required
def list():
    status = request.args.get('status', '')
    
    if current_user.has_role('admin') or current_user.has_role('secretary'):
        query = LearningRecord.query
    else:
        query = LearningRecord.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    records = query.order_by(LearningRecord.created_at.desc()).all()
    
    return render_template(
        'learnings/list.html',
        records=records,
        status=status
    )

@learnings.route('/<int:record_id>')
@login_required
def detail(record_id):
    record = LearningRecord.query.get_or_404(record_id)
    
    if not (current_user.has_role('admin') or current_user.has_role('secretary')):
        if record.user_id != current_user.id:
            flash('您没有权限查看此学习记录', 'danger')
            return redirect(url_for('learnings.list'))
    
    return render_template('learnings/detail.html', record=record)

@learnings.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        learning_date = None
        if request.form.get('learning_date'):
            try:
                learning_date = datetime.strptime(
                    request.form.get('learning_date'), 
                    '%Y-%m-%d'
                ).date()
            except ValueError:
                pass
        
        duration_minutes = request.form.get('duration_minutes')
        if duration_minutes:
            duration_minutes = int(duration_minutes)
        
        record = LearningRecord(
            user_id=current_user.id,
            title=request.form.get('title'),
            content=request.form.get('content'),
            learning_type=request.form.get('learning_type'),
            learning_date=learning_date,
            duration_minutes=duration_minutes
        )
        
        try:
            db.session.add(record)
            db.session.commit()
            flash('学习记录提交成功', 'success')
            return redirect(url_for('learnings.detail', record_id=record.id))
        except Exception as e:
            db.session.rollback()
            flash(f'提交失败: {str(e)}', 'danger')
    
    return render_template('learnings/create.html')

@learnings.route('/<int:record_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(record_id):
    record = LearningRecord.query.get_or_404(record_id)
    
    if record.user_id != current_user.id and not (current_user.has_role('admin') or current_user.has_role('secretary')):
        flash('您没有权限编辑此学习记录', 'danger')
        return redirect(url_for('learnings.list'))
    
    if record.status != 'pending':
        flash('已审核的学习记录无法编辑', 'warning')
        return redirect(url_for('learnings.detail', record_id=record.id))
    
    if request.method == 'POST':
        record.title = request.form.get('title', record.title)
        record.content = request.form.get('content', record.content)
        record.learning_type = request.form.get('learning_type')
        
        learning_date = request.form.get('learning_date')
        if learning_date:
            try:
                record.learning_date = datetime.strptime(learning_date, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        duration_minutes = request.form.get('duration_minutes')
        if duration_minutes:
            record.duration_minutes = int(duration_minutes)
        
        try:
            db.session.commit()
            flash('学习记录更新成功', 'success')
            return redirect(url_for('learnings.detail', record_id=record.id))
        except Exception as e:
            db.session.rollback()
            flash(f'更新失败: {str(e)}', 'danger')
    
    return render_template('learnings/edit.html', record=record)

@learnings.route('/<int:record_id>/delete', methods=['POST'])
@login_required
def delete(record_id):
    record = LearningRecord.query.get_or_404(record_id)
    
    if record.user_id != current_user.id and not (current_user.has_role('admin') or current_user.has_role('secretary')):
        flash('您没有权限删除此学习记录', 'danger')
        return redirect(url_for('learnings.list'))
    
    if record.status != 'pending':
        flash('已审核的学习记录无法删除', 'warning')
        return redirect(url_for('learnings.detail', record_id=record.id))
    
    try:
        db.session.delete(record)
        db.session.commit()
        flash('学习记录已删除', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除失败: {str(e)}', 'danger')
    
    return redirect(url_for('learnings.list'))

@learnings.route('/pending')
@login_required
@admin_or_secretary_required
def pending():
    records = LearningRecord.query.filter_by(
        status='pending'
    ).order_by(LearningRecord.created_at.asc()).all()
    
    return render_template('learnings/pending.html', records=records)

@learnings.route('/<int:record_id>/verify', methods=['GET', 'POST'])
@login_required
@admin_or_secretary_required
def verify(record_id):
    record = LearningRecord.query.get_or_404(record_id)
    
    if record.status != 'pending':
        flash('此学习记录已处理', 'warning')
        return redirect(url_for('learnings.detail', record_id=record.id))
    
    if request.method == 'POST':
        action = request.form.get('action')
        feedback = request.form.get('feedback')
        
        if action == 'approve':
            record.status = 'approved'
            record.verified_by = current_user.id
            record.verified_at = datetime.utcnow()
            record.feedback = feedback
            
            try:
                db.session.commit()
                
                # 给予积分
                if record.duration_minutes and record.duration_minutes >= 30:
                    points = min(int(record.duration_minutes / 60) * 10, 30)
                    score = Score(
                        user_id=record.user_id,
                        score_type='learning',
                        points=points,
                        description=f'学习审核通过: {record.title}',
                        reference_id=record.id,
                        reference_type='learning'
                    )
                    db.session.add(score)
                    db.session.commit()
                    flash(f'审核通过！已发放{points}积分', 'success')
                else:
                    flash('审核通过', 'success')
            except Exception as e:
                db.session.rollback()
                flash(f'操作失败: {str(e)}', 'danger')
        
        elif action == 'reject':
            record.status = 'rejected'
            record.verified_by = current_user.id
            record.verified_at = datetime.utcnow()
            record.feedback = feedback
            
            try:
                db.session.commit()
                flash('审核已驳回', 'warning')
            except Exception as e:
                db.session.rollback()
                flash(f'操作失败: {str(e)}', 'danger')
        
        return redirect(url_for('learnings.detail', record_id=record.id))
    
    return render_template('learnings/verify.html', record=record)
