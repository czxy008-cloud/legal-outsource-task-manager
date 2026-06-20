"""
工作日志服务 - 过程留痕监控
外包方需定期上传工作日志，系统记录工作内容与耗时，作为绩效评估依据
"""
from datetime import datetime, date
from decimal import Decimal

from app import db
from app.models import WorkLog, TaskDispatch


def add_work_log(task_id, team_id, log_data):
    """
    新增工作日志
    同时累加工单的总工作时长
    """
    task = TaskDispatch.query.get(task_id)
    if not task:
        return False, '工单不存在', None

    if task.team_id != team_id:
        return False, '该工单不属于此团队', None

    log_date = log_data.get('log_date')
    if isinstance(log_date, str):
        log_date = datetime.strptime(log_date, '%Y-%m-%d').date()
    elif not isinstance(log_date, date):
        log_date = date.today()

    work_hours = Decimal(str(log_data.get('work_hours', 0)))
    if work_hours <= 0:
        return False, '工作时长必须大于0', None
    if work_hours > 24:
        return False, '单日工作时长不能超过24小时', None

    work_log = WorkLog(
        task_id=task_id,
        team_id=team_id,
        log_date=log_date,
        work_content=log_data['work_content'],
        work_hours=work_hours,
        stage=log_data.get('stage'),
        operator_name=log_data.get('operator_name'),
    )

    db.session.add(work_log)

    task.total_work_hours = (task.total_work_hours or Decimal('0')) + work_hours

    db.session.flush()

    return True, '日志提交成功', work_log


def get_task_work_logs(task_id, page=1, page_size=20):
    """
    获取指定工单的工作日志列表
    """
    query = WorkLog.query.filter(WorkLog.task_id == task_id)
    total = query.count()
    logs = query.order_by(WorkLog.log_date.desc(), WorkLog.created_at.desc()) \
        .offset((page - 1) * page_size) \
        .limit(page_size) \
        .all()

    total_hours = sum(Decimal(str(log.work_hours)) for log in
                      WorkLog.query.filter(WorkLog.task_id == task_id).all())

    return {
        'total': total,
        'page': page,
        'page_size': page_size,
        'total_hours': float(total_hours),
        'list': [log.to_dict() for log in logs],
    }


def get_team_work_logs(team_id, start_date=None, end_date=None, page=1, page_size=20):
    """
    获取指定团队的工作日志（按日期范围筛选）
    """
    query = WorkLog.query.filter(WorkLog.team_id == team_id)

    if start_date:
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        query = query.filter(WorkLog.log_date >= start_date)

    if end_date:
        if isinstance(end_date, str):
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        query = query.filter(WorkLog.log_date <= end_date)

    total = query.count()
    logs = query.order_by(WorkLog.log_date.desc(), WorkLog.created_at.desc()) \
        .offset((page - 1) * page_size) \
        .limit(page_size) \
        .all()

    return {
        'total': total,
        'page': page,
        'page_size': page_size,
        'list': [log.to_dict() for log in logs],
    }


def get_work_log_statistics(task_id=None, team_id=None):
    """
    获取工作统计数据
    """
    query = WorkLog.query

    if task_id:
        query = query.filter(WorkLog.task_id == task_id)
    if team_id:
        query = query.filter(WorkLog.team_id == team_id)

    logs = query.all()

    total_hours = sum(Decimal(str(log.work_hours)) for log in logs)
    log_dates = set(log.log_date for log in logs)

    return {
        'total_logs': len(logs),
        'total_hours': float(total_hours),
        'work_days': len(log_dates),
        'avg_hours_per_day': round(float(total_hours) / len(log_dates), 2) if log_dates else 0,
    }
