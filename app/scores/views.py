from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from app.scores import scores
from app.models import Score, User, Member
from app import db
from datetime import datetime, timedelta

def admin_or_secretary_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not (current_user.has_role('admin') or current_user.has_role('secretary')):
            flash('您没有权限访问此页面', 'danger')
            return redirect(url_for('main.dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@scores.route('/')
@login_required
def index():
    user_id = current_user.id
    
    # 获取总积分
    total_score = Score.get_total_score(user_id)
    
    # 获取积分历史
    scores_list = Score.query.filter_by(
        user_id=user_id
    ).order_by(Score.created_at.desc()).limit(50).all()
    
    # 统计不同类型的积分
    score_types = db.session.query(
        Score.score_type,
        db.func.sum(Score.points).label('total')
    ).filter_by(user_id=user_id).group_by(Score.score_type).all()
    
    # 统计本月积分
    first_day_of_month = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    monthly_scores = db.session.query(
        db.func.sum(Score.points)
    ).filter(
        Score.user_id == user_id,
        Score.created_at >= first_day_of_month
    ).scalar() or 0
    
    return render_template(
        'scores/index.html',
        total_score=total_score,
        scores=scores_list,
        score_types=score_types,
        monthly_scores=monthly_scores
    )

@scores.route('/history')
@login_required
def history():
    score_type = request.args.get('score_type', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    query = Score.query.filter_by(user_id=current_user.id)
    
    if score_type:
        query = query.filter_by(score_type=score_type)
    if start_date:
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(Score.created_at >= start)
        except ValueError:
            pass
    if end_date:
        try:
            end = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(Score.created_at < end)
        except ValueError:
            pass
    
    scores_list = query.order_by(Score.created_at.desc()).all()
    
    score_types = db.session.query(Score.score_type).distinct().all()
    score_types = [t[0] for t in score_types]
    
    return render_template(
        'scores/history.html',
        scores=scores_list,
        score_types=score_types,
        current_type=score_type,
        start_date=start_date,
        end_date=end_date
    )

@scores.route('/ranking')
@login_required
def ranking():
    # 计算所有用户的积分排名
    ranking_data = db.session.query(
        Score.user_id,
        db.func.sum(Score.points).label('total_score')
    ).group_by(Score.user_id).order_by(
        db.func.sum(Score.points).desc()
    ).all()
    
    # 获取用户信息
    user_rankings = []
    for user_id, total_score in ranking_data:
        user = User.query.get(user_id)
        member = Member.query.filter_by(user_id=user_id).first()
        if user and member:
            user_rankings.append({
                'user_id': user_id,
                'username': user.username,
                'name': member.name,
                'party_branch': member.party_branch,
                'total_score': total_score
            })
    
    # 找到当前用户的排名
    my_rank = None
    my_score = Score.get_total_score(current_user.id)
    for i, ranking in enumerate(user_rankings, 1):
        if ranking['user_id'] == current_user.id:
            my_rank = i
            break
    
    return render_template(
        'scores/ranking.html',
        user_rankings=user_rankings,
        my_rank=my_rank,
        my_score=my_score
    )

@scores.route('/admin')
@login_required
@admin_or_secretary_required
def admin():
    # 获取所有用户的积分统计
    score_type = request.args.get('score_type', '')
    branch = request.args.get('branch', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    # 基础查询
    subquery = db.session.query(
        Score.user_id,
        db.func.sum(Score.points).label('total_score')
    )
    
    if score_type:
        subquery = subquery.filter_by(score_type=score_type)
    if start_date:
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d')
            subquery = subquery.filter(Score.created_at >= start)
        except ValueError:
            pass
    if end_date:
        try:
            end = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            subquery = subquery.filter(Score.created_at < end)
        except ValueError:
            pass
    
    subquery = subquery.group_by(Score.user_id).subquery()
    
    # 关联用户和党员信息
    query = db.session.query(
        subquery.c.user_id,
        subquery.c.total_score,
        User.username,
        Member.name,
        Member.party_branch
    ).join(User, User.id == subquery.c.user_id)
    
    query = query.outerjoin(Member, Member.user_id == subquery.c.user_id)
    
    if branch:
        query = query.filter(Member.party_branch == branch)
    
    results = query.order_by(subquery.c.total_score.desc()).all()
    
    user_rankings = []
    for row in results:
        user_rankings.append({
            'user_id': row.user_id,
            'username': row.username,
            'name': row.name,
            'party_branch': row.party_branch,
            'total_score': row.total_score
        })
    
    # 获取筛选条件选项
    score_types = db.session.query(Score.score_type).distinct().all()
    score_types = [t[0] for t in score_types]
    
    branches = db.session.query(Member.party_branch).distinct().all()
    branches = [b[0] for b in branches if b[0]]
    
    return render_template(
        'scores/admin.html',
        user_rankings=user_rankings,
        score_types=score_types,
        branches=branches,
        current_type=score_type,
        current_branch=branch,
        start_date=start_date,
        end_date=end_date
    )

@scores.route('/user/<int:user_id>')
@login_required
@admin_or_secretary_required
def user_detail(user_id):
    user = User.query.get_or_404(user_id)
    member = Member.query.filter_by(user_id=user_id).first()
    total_score = Score.get_total_score(user_id)
    
    # 获取积分历史
    scores_list = Score.query.filter_by(
        user_id=user_id
    ).order_by(Score.created_at.desc()).all()
    
    # 统计不同类型的积分
    score_types = db.session.query(
        Score.score_type,
        db.func.sum(Score.points).label('total')
    ).filter_by(user_id=user_id).group_by(Score.score_type).all()
    
    return render_template(
        'scores/user_detail.html',
        user=user,
        member=member,
        total_score=total_score,
        scores=scores_list,
        score_types=score_types
    )

@scores.route('/award', methods=['GET', 'POST'])
@login_required
@admin_or_secretary_required
def award():
    if request.method == 'POST':
        user_id = request.form.get('user_id', type=int)
        points = request.form.get('points', type=int)
        score_type = request.form.get('score_type')
        description = request.form.get('description')
        
        if not points or points <= 0:
            flash('积分数必须大于0', 'danger')
            return redirect(url_for('scores.award'))
        
        user = User.query.get(user_id)
        if not user:
            flash('用户不存在', 'danger')
            return redirect(url_for('scores.award'))
        
        try:
            score = Score(
                user_id=user_id,
                score_type=score_type or 'award',
                points=points,
                description=description or '管理员奖励/处罚'
            )
            db.session.add(score)
            db.session.commit()
            flash(f'积分{points}分已发放给用户: {user.username}', 'success')
            return redirect(url_for('scores.admin'))
        except Exception as e:
            db.session.rollback()
            flash(f'发放失败: {str(e)}', 'danger')
    
    # 获取所有活跃用户
    users = User.query.filter_by(is_active=True).all()
    user_list = []
    for user in users:
        member = Member.query.filter_by(user_id=user.id).first()
        user_list.append({
            'id': user.id,
            'username': user.username,
            'name': member.name if member else user.username
        })
    
    return render_template(
        'scores/award.html',
        users=user_list
    )
