from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from app.reports import reports
from app.models import Report, Score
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

@reports.route('/')
@login_required
def list():
    status = request.args.get('status', '')
    report_type = request.args.get('report_type', '')
    
    if current_user.has_role('admin') or current_user.has_role('secretary'):
        query = Report.query
    else:
        query = Report.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    if report_type:
        query = query.filter_by(report_type=report_type)
    
    reports_list = query.order_by(Report.created_at.desc()).all()
    
    return render_template(
        'reports/list.html',
        reports=reports_list,
        status=status,
        report_type=report_type
    )

@reports.route('/<int:report_id>')
@login_required
def detail(report_id):
    report = Report.query.get_or_404(report_id)
    
    if not (current_user.has_role('admin') or current_user.has_role('secretary')):
        if report.user_id != current_user.id:
            flash('您没有权限查看此思想汇报', 'danger')
            return redirect(url_for('reports.list'))
    
    return render_template('reports/detail.html', report=report)

@reports.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        report = Report(
            user_id=current_user.id,
            report_type=request.form.get('report_type'),
            title=request.form.get('title'),
            content=request.form.get('content')
        )
        
        try:
            db.session.add(report)
            db.session.commit()
            flash('思想汇报提交成功', 'success')
            return redirect(url_for('reports.detail', report_id=report.id))
        except Exception as e:
            db.session.rollback()
            flash(f'提交失败: {str(e)}', 'danger')
    
    return render_template('reports/create.html')

@reports.route('/<int:report_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(report_id):
    report = Report.query.get_or_404(report_id)
    
    if report.user_id != current_user.id and not (current_user.has_role('admin') or current_user.has_role('secretary')):
        flash('您没有权限编辑此思想汇报', 'danger')
        return redirect(url_for('reports.list'))
    
    if report.status != 'submitted':
        flash('已审阅的思想汇报无法编辑', 'warning')
        return redirect(url_for('reports.detail', report_id=report.id))
    
    if request.method == 'POST':
        report.report_type = request.form.get('report_type', report.report_type)
        report.title = request.form.get('title', report.title)
        report.content = request.form.get('content', report.content)
        
        try:
            db.session.commit()
            flash('思想汇报更新成功', 'success')
            return redirect(url_for('reports.detail', report_id=report.id))
        except Exception as e:
            db.session.rollback()
            flash(f'更新失败: {str(e)}', 'danger')
    
    return render_template('reports/edit.html', report=report)

@reports.route('/<int:report_id>/delete', methods=['POST'])
@login_required
def delete(report_id):
    report = Report.query.get_or_404(report_id)
    
    if report.user_id != current_user.id and not (current_user.has_role('admin') or current_user.has_role('secretary')):
        flash('您没有权限删除此思想汇报', 'danger')
        return redirect(url_for('reports.list'))
    
    if report.status != 'submitted':
        flash('已审阅的思想汇报无法删除', 'warning')
        return redirect(url_for('reports.detail', report_id=report.id))
    
    try:
        db.session.delete(report)
        db.session.commit()
        flash('思想汇报已删除', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除失败: {str(e)}', 'danger')
    
    return redirect(url_for('reports.list'))

@reports.route('/pending')
@login_required
@admin_or_secretary_required
def pending():
    reports_list = Report.query.filter_by(
        status='submitted'
    ).order_by(Report.created_at.asc()).all()
    
    return render_template('reports/pending.html', reports=reports_list)

@reports.route('/<int:report_id>/review', methods=['GET', 'POST'])
@login_required
@admin_or_secretary_required
def review(report_id):
    report = Report.query.get_or_404(report_id)
    
    if report.status != 'submitted':
        flash('此思想汇报已处理', 'warning')
        return redirect(url_for('reports.detail', report_id=report.id))
    
    if request.method == 'POST':
        action = request.form.get('action')
        feedback = request.form.get('feedback')
        
        if action == 'approve':
            report.status = 'approved'
            report.reviewed_by = current_user.id
            report.reviewed_at = datetime.utcnow()
            report.feedback = feedback
            
            try:
                db.session.commit()
                
                # 给予积分
                points = 15
                score = Score(
                    user_id=report.user_id,
                    score_type='report',
                    points=points,
                    description=f'思想汇报审阅通过: {report.title}',
                    reference_id=report.id,
                    reference_type='report'
                )
                db.session.add(score)
                db.session.commit()
                flash(f'审阅通过！已发放{points}积分', 'success')
            except Exception as e:
                db.session.rollback()
                flash(f'操作失败: {str(e)}', 'danger')
        
        elif action == 'reject':
            report.status = 'rejected'
            report.reviewed_by = current_user.id
            report.reviewed_at = datetime.utcnow()
            report.feedback = feedback
            
            try:
                db.session.commit()
                flash('审阅已驳回', 'warning')
            except Exception as e:
                db.session.rollback()
                flash(f'操作失败: {str(e)}', 'danger')
        
        return redirect(url_for('reports.detail', report_id=report.id))
    
    return render_template('reports/review.html', report=report)
