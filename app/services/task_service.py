"""
任务智能分发服务
根据外包律师的专业领域、当前负载与质量评分，自动将案件指派给最合适的团队
"""
import json
import random
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from app import db
from app.models import OutsourceTeam, TaskDispatch


def generate_task_no():
    """生成唯一工单号"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    suffix = str(uuid.uuid4().hex)[:6].upper()
    return f'WD{timestamp}{suffix}'


def calculate_team_score(team, case_type):
    """
    计算团队综合匹配得分
    权重分配:
    - 专业匹配度: 40%
    - 负载情况: 35% (负载越低得分越高)
    - 历史质量评分: 25%
    """
    score = 0.0

    specialty_fields = team.specialty_fields
    if isinstance(specialty_fields, str):
        try:
            specialty_fields = json.loads(specialty_fields)
        except (json.JSONDecodeError, TypeError):
            specialty_fields = []

    if not isinstance(specialty_fields, list):
        specialty_fields = []

    if case_type in specialty_fields:
        score += 40.0
    else:
        for field in specialty_fields:
            if field in case_type or case_type in field:
                score += 25.0
                break

    if team.max_load > 0:
        load_ratio = team.current_load / team.max_load
        if load_ratio < 0.3:
            load_score = 35.0
        elif load_ratio < 0.6:
            load_score = 35.0 * (1 - load_ratio * 0.5)
        else:
            load_score = 35.0 * (1 - load_ratio)
        score += load_score

    if team.quality_score:
        quality_score = float(team.quality_score) * 2.5
        score += quality_score

    return round(score, 2)


def find_best_team(case_type, exclude_team_ids=None):
    """
    查找最适合处理该案件的团队
    筛选条件:
    1. 团队状态正常 (status=1)
    2. 当前负载未达到上限
    3. 排除指定团队ID（如重试分发时）
    按综合得分从高到低排序，返回最优团队
    """
    exclude_team_ids = exclude_team_ids or []

    teams = OutsourceTeam.query.filter(
        OutsourceTeam.status == 1,
        OutsourceTeam.current_load < OutsourceTeam.max_load
    ).all()

    if exclude_team_ids:
        teams = [t for t in teams if t.id not in exclude_team_ids]

    if not teams:
        return None

    scored_teams = []
    for team in teams:
        s = calculate_team_score(team, case_type)
        scored_teams.append((s, team))

    scored_teams.sort(key=lambda x: x[0], reverse=True)

    top_score = scored_teams[0][0]
    top_teams = [t for s, t in scored_teams if s >= top_score * 0.95]

    return random.choice(top_teams) if len(top_teams) > 1 else scored_teams[0][1]


def create_task(data):
    """
    创建新工单（待分发状态）
    """
    task_no = generate_task_no()

    deadline_str = data.get('deadline_time')
    if isinstance(deadline_str, str):
        deadline_time = datetime.strptime(deadline_str, '%Y-%m-%d %H:%M:%S')
    elif isinstance(deadline_str, datetime):
        deadline_time = deadline_str
    else:
        deadline_time = datetime.now() + timedelta(days=7)

    task = TaskDispatch(
        task_no=task_no,
        case_title=data['case_title'],
        case_description=data.get('case_description', ''),
        case_type=data['case_type'],
        case_level=data.get('case_level', 2),
        client_name=data['client_name'],
        client_contact=data.get('client_contact'),
        client_phone=data.get('client_phone'),
        deadline_time=deadline_time,
        service_fee=data.get('service_fee'),
        status=TaskDispatch.STATUS_PENDING,
        remark=data.get('remark'),
    )

    db.session.add(task)
    db.session.flush()

    return task


def auto_dispatch_task(task_id, assigned_by='system'):
    """
    自动分发任务给最优团队
    返回 (success: bool, message: str, team: OutsourceTeam or None)
    """
    task = TaskDispatch.query.get(task_id)
    if not task:
        return False, '工单不存在', None

    if task.status != TaskDispatch.STATUS_PENDING and task.status != TaskDispatch.STATUS_RETURNED:
        return False, f'当前工单状态({task.status})不允许分发', None

    best_team = find_best_team(task.case_type)
    if not best_team:
        return False, '没有可用的外包团队，请检查团队配置', None

    task.team_id = best_team.id
    task.status = TaskDispatch.STATUS_DISPATCHED
    task.dispatch_time = datetime.now()
    task.assigned_by = assigned_by

    best_team.current_load += 1

    db.session.flush()

    return True, f'已成功分发给团队: {best_team.team_name}', best_team


def manual_dispatch_task(task_id, team_id, assigned_by='admin'):
    """
    手动指定团队分发任务
    注意：退回状态的工单，原团队负载已在退回时释放，重新分发时只需增加新团队负载
    """
    task = TaskDispatch.query.get(task_id)
    if not task:
        return False, '工单不存在', None

    if task.status not in (TaskDispatch.STATUS_PENDING, TaskDispatch.STATUS_RETURNED):
        return False, f'当前工单状态不允许分发', None

    team = OutsourceTeam.query.get(team_id)
    if not team or team.status != 1:
        return False, '指定的团队不存在或已停用', None

    if team.current_load >= team.max_load:
        return False, '指定团队负载已满，请选择其他团队', None

    old_team_id = task.team_id
    old_status = task.status

    if old_team_id and old_team_id != team_id:
        if old_status == TaskDispatch.STATUS_PENDING:
            pass
        elif old_status == TaskDispatch.STATUS_RETURNED:
            pass
        else:
            old_team = OutsourceTeam.query.get(old_team_id)
            if old_team and old_team.current_load > 0:
                old_team.current_load -= 1

    task.team_id = team_id
    task.status = TaskDispatch.STATUS_DISPATCHED
    task.dispatch_time = datetime.now()
    task.assigned_by = assigned_by

    team.current_load += 1

    db.session.flush()

    return True, f'已指定给团队: {team.team_name}', team


def submit_task(task_id):
    """
    外包团队提交工单
    支持进行中状态提交、退回状态重新提交
    """
    task = TaskDispatch.query.get(task_id)
    if not task:
        return False, '工单不存在'

    if task.status not in (TaskDispatch.STATUS_DISPATCHED, TaskDispatch.STATUS_RETURNED):
        return False, '当前工单状态不允许提交'

    if task.status == TaskDispatch.STATUS_RETURNED:
        if task.team_id:
            team = OutsourceTeam.query.get(task.team_id)
            if team and team.current_load < team.max_load:
                team.current_load += 1
            elif team and team.current_load >= team.max_load:
                return False, '团队负载已满，无法提交'

    task.status = TaskDispatch.STATUS_SUBMITTED
    task.submit_time = datetime.now()

    db.session.flush()

    return True, '提交成功'


def complete_task(task_id):
    """
    确认工单完成（无抽检或抽检通过后）
    """
    task = TaskDispatch.query.get(task_id)
    if not task:
        return False, '工单不存在'

    if task.status not in (TaskDispatch.STATUS_SUBMITTED,):
        return False, '当前工单状态不允许完成确认'

    task.status = TaskDispatch.STATUS_COMPLETED
    task.complete_time = datetime.now()

    if task.team_id:
        team = OutsourceTeam.query.get(task.team_id)
        if team and team.current_load > 0:
            team.current_load -= 1

    db.session.flush()

    return True, '工单已完成'


def return_task(task_id, reason=None):
    """
    退回工单（抽检不合格或其他原因）
    退回后释放团队负载
    """
    task = TaskDispatch.query.get(task_id)
    if not task:
        return False, '工单不存在'

    if task.status not in (TaskDispatch.STATUS_SUBMITTED, TaskDispatch.STATUS_DISPATCHED):
        return False, '当前工单状态不允许退回'

    task.status = TaskDispatch.STATUS_RETURNED
    task.revision_count += 1

    if task.team_id:
        team = OutsourceTeam.query.get(task.team_id)
        if team and team.current_load > 0:
            team.current_load -= 1

    if reason:
        task.remark = (task.remark or '') + f'\n[退回原因] {reason} (时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")})'

    db.session.flush()

    return True, '工单已退回'


def cancel_task(task_id, reason=None):
    """
    取消工单
    """
    task = TaskDispatch.query.get(task_id)
    if not task:
        return False, '工单不存在'

    if task.status in (TaskDispatch.STATUS_COMPLETED, TaskDispatch.STATUS_CANCELLED):
        return False, '当前工单状态不允许取消'

    old_status = task.status
    task.status = TaskDispatch.STATUS_CANCELLED

    if task.team_id and old_status in (TaskDispatch.STATUS_DISPATCHED, TaskDispatch.STATUS_SUBMITTED):
        team = OutsourceTeam.query.get(task.team_id)
        if team and team.current_load > 0:
            team.current_load -= 1

    if reason:
        task.remark = (task.remark or '') + f'\n[取消原因] {reason}'

    db.session.flush()

    return True, '工单已取消'


def get_task_list(page=1, page_size=20, status=None, case_type=None, team_id=None, keyword=None):
    """
    分页查询工单列表
    """
    query = TaskDispatch.query

    if status is not None:
        query = query.filter(TaskDispatch.status == status)

    if case_type:
        query = query.filter(TaskDispatch.case_type == case_type)

    if team_id:
        query = query.filter(TaskDispatch.team_id == team_id)

    if keyword:
        query = query.filter(
            db.or_(
                TaskDispatch.case_title.like(f'%{keyword}%'),
                TaskDispatch.task_no.like(f'%{keyword}%'),
                TaskDispatch.client_name.like(f'%{keyword}%'),
            )
        )

    total = query.count()
    tasks = query.order_by(TaskDispatch.created_at.desc()) \
        .offset((page - 1) * page_size) \
        .limit(page_size) \
        .all()

    return {
        'total': total,
        'page': page,
        'page_size': page_size,
        'list': [t.to_dict(include_team=True) for t in tasks],
    }
