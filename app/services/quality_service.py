"""
质量抽检服务 - 随机抽检机制
质检员按比例抽取已完成案件进行复核，填写扣分项与改进建议
不合格案件退回重做并扣除相应服务费
"""
import random
import uuid
from datetime import datetime, date, timedelta
from decimal import Decimal

from app import db
from app.models import (
    QualityCheck, TaskDispatch, CheckBatch, OutsourceTeam
)


def generate_check_no():
    """生成唯一抽检单号"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    suffix = str(uuid.uuid4().hex)[:6].upper()
    return f'CJ{timestamp}{suffix}'


def generate_batch_no():
    """生成唯一抽检批次号"""
    timestamp = datetime.now().strftime('%Y%m%d')
    suffix = str(uuid.uuid4().hex)[:4].upper()
    return f'PC{timestamp}{suffix}'


def get_completed_tasks_for_sampling(start_date, end_date, exclude_checked=True):
    """
    获取指定时间范围内已完成且可抽检的工单
    exclude_checked: 排除已抽检过的
    说明: end_date会自动加1天，以包含end_date当天全天完成的工单
    """
    if isinstance(start_date, date):
        start_datetime = datetime.combine(start_date, datetime.min.time())
    else:
        start_datetime = start_date

    if isinstance(end_date, date):
        end_datetime = datetime.combine(end_date + timedelta(days=1), datetime.min.time())
    else:
        end_datetime = end_date

    query = TaskDispatch.query.filter(
        TaskDispatch.status == TaskDispatch.STATUS_COMPLETED,
        TaskDispatch.complete_time >= start_datetime,
        TaskDispatch.complete_time < end_datetime,
    )

    if exclude_checked:
        checked_task_ids = db.session.query(QualityCheck.task_id).distinct()
        query = query.filter(~TaskDispatch.id.in_(checked_task_ids))

    return query.all()


def create_check_batch(batch_data):
    """
    创建抽检批次
    """
    start_date = batch_data.get('start_date')
    end_date = batch_data.get('end_date')

    if isinstance(start_date, str):
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    if isinstance(end_date, str):
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()

    if not start_date or not end_date:
        return False, '请指定抽检日期范围', None

    if start_date > end_date:
        return False, '起始日期不能晚于结束日期', None

    total_tasks = len(get_completed_tasks_for_sampling(start_date, end_date))

    batch = CheckBatch(
        batch_no=generate_batch_no(),
        check_type=batch_data.get('check_type', 1),
        sampling_ratio=Decimal(str(batch_data.get('sampling_ratio', 20))),
        total_tasks=total_tasks,
        sampled_count=0,
        checker_name=batch_data.get('checker_name'),
        start_date=start_date,
        end_date=end_date,
        status=CheckBatch.STATUS_PENDING,
    )

    db.session.add(batch)
    db.session.flush()

    return True, '抽检批次创建成功', batch


def execute_random_sampling(batch_id):
    """
    执行随机抽检
    按设定比例从已完成案件中随机抽取
    """
    batch = CheckBatch.query.get(batch_id)
    if not batch:
        return False, '抽检批次不存在', []

    if batch.status == CheckBatch.STATUS_COMPLETED:
        return False, '该批次已完成抽检', []

    tasks = get_completed_tasks_for_sampling(batch.start_date, batch.end_date)
    batch.total_tasks = len(tasks)

    if not tasks:
        batch.status = CheckBatch.STATUS_COMPLETED
        batch.sampled_count = 0
        db.session.flush()
        return True, '没有可抽检的案件', []

    ratio = float(batch.sampling_ratio) / 100.0
    sample_count = max(1, int(len(tasks) * ratio))
    sample_count = min(sample_count, len(tasks))

    sampled_tasks = random.sample(tasks, sample_count)

    check_records = []
    for task in sampled_tasks:
        check = QualityCheck(
            task_id=task.id,
            check_no=generate_check_no(),
            check_type=QualityCheck.TYPE_RANDOM if batch.check_type == 1 else QualityCheck.TYPE_RECHECK,
            checker_name=batch.checker_name or '',
            check_result=0,
            return_rework=0,
        )
        db.session.add(check)
        check_records.append(check)

    batch.sampled_count = len(check_records)
    batch.status = CheckBatch.STATUS_PROCESSING

    db.session.flush()

    return True, f'已随机抽取 {len(check_records)} 个案件', check_records


def submit_quality_check(check_id, check_data):
    """
    提交质检结果
    包含评分、扣分项、改进建议、是否退回重做、费用扣除等
    """
    check = QualityCheck.query.get(check_id)
    if not check:
        return False, '抽检记录不存在'

    task = TaskDispatch.query.get(check.task_id)
    if not task:
        return False, '关联工单不存在'

    check_result = check_data.get('check_result')
    if check_result not in (QualityCheck.RESULT_PASS, QualityCheck.RESULT_RECTIFY, QualityCheck.RESULT_FAIL):
        return False, '无效的抽检结果'

    check.check_result = check_result
    check.score = Decimal(str(check_data.get('score', 0))) if check_data.get('score') else None
    check.deduct_items = check_data.get('deduct_items', [])
    check.improvement_suggestions = check_data.get('improvement_suggestions')
    check.checker_name = check_data.get('checker_name', check.checker_name)
    check.check_time = datetime.now()
    check.remark = check_data.get('remark')

    deduct_items = check_data.get('deduct_items', [])
    total_deduct = sum(Decimal(str(item.get('points', 0))) for item in deduct_items)
    check.total_deduct_points = total_deduct

    fee_deduction = Decimal(str(check_data.get('fee_deduction', 0)))
    check.fee_deduction = fee_deduction

    return_rework = check_data.get('return_rework', 0)
    check.return_rework = return_rework

    if return_rework:
        rework_deadline = check_data.get('rework_deadline')
        if isinstance(rework_deadline, str):
            rework_deadline = datetime.strptime(rework_deadline, '%Y-%m-%d %H:%M:%S')
        check.rework_deadline = rework_deadline

        task.status = TaskDispatch.STATUS_RETURNED
        task.revision_count += 1
        task.deduct_fee = (task.deduct_fee or Decimal('0')) + fee_deduction
    else:
        if fee_deduction > 0:
            task.deduct_fee = (task.deduct_fee or Decimal('0')) + fee_deduction

    db.session.flush()

    return True, '质检结果已提交'


def submit_rework_check(check_id, passed, check_data=None):
    """
    提交重做复检结果
    """
    check = QualityCheck.query.get(check_id)
    if not check:
        return False, '抽检记录不存在'

    if not check.return_rework:
        return False, '该案件未退回重做，无需复检'

    task = TaskDispatch.query.get(check.task_id)
    if not task:
        return False, '关联工单不存在'

    check.rework_check_time = datetime.now()
    check.rework_passed = 1 if passed else 0

    if passed:
        task.status = TaskDispatch.STATUS_COMPLETED
        task.complete_time = datetime.now()

        if task.team_id:
            team = OutsourceTeam.query.get(task.team_id)
            if team and team.current_load > 0:
                team.current_load -= 1

        if check_data:
            if check_data.get('score') is not None:
                check.score = Decimal(str(check_data['score']))
            if check_data.get('improvement_suggestions'):
                check.improvement_suggestions = check_data['improvement_suggestions']
    else:
        if check_data and check_data.get('rework_deadline'):
            rework_deadline = check_data['rework_deadline']
            if isinstance(rework_deadline, str):
                rework_deadline = datetime.strptime(rework_deadline, '%Y-%m-%d %H:%M:%S')
            check.rework_deadline = rework_deadline

        if check_data and check_data.get('fee_deduction'):
            extra_fee = Decimal(str(check_data['fee_deduction']))
            check.fee_deduction = (check.fee_deduction or Decimal('0')) + extra_fee
            task.deduct_fee = (task.deduct_fee or Decimal('0')) + extra_fee

    db.session.flush()

    return True, '复检结果已提交'


def get_check_list(page=1, page_size=20, check_result=None, check_type=None, task_id=None, return_rework=None):
    """
    分页查询抽检记录列表
    """
    query = QualityCheck.query

    if check_result is not None:
        query = query.filter(QualityCheck.check_result == check_result)
    if check_type is not None:
        query = query.filter(QualityCheck.check_type == check_type)
    if task_id:
        query = query.filter(QualityCheck.task_id == task_id)
    if return_rework is not None:
        query = query.filter(QualityCheck.return_rework == return_rework)

    total = query.count()
    checks = query.order_by(QualityCheck.check_time.desc(), QualityCheck.created_at.desc()) \
        .offset((page - 1) * page_size) \
        .limit(page_size) \
        .all()

    return {
        'total': total,
        'page': page,
        'page_size': page_size,
        'list': [c.to_dict(include_task=True) for c in checks],
    }


def get_check_detail(check_id):
    """获取抽检详情"""
    check = QualityCheck.query.get(check_id)
    if not check:
        return None
    return check


def get_quality_statistics(start_date=None, end_date=None):
    """
    获取质量统计数据
    """
    query = QualityCheck.query.filter(QualityCheck.check_result != 0)

    if start_date:
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, '%Y-%m-%d')
        query = query.filter(QualityCheck.check_time >= start_date)

    if end_date:
        if isinstance(end_date, str):
            end_date = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
        query = query.filter(QualityCheck.check_time < end_date)

    checks = query.all()

    total = len(checks)
    pass_count = sum(1 for c in checks if c.check_result == QualityCheck.RESULT_PASS)
    rectify_count = sum(1 for c in checks if c.check_result == QualityCheck.RESULT_RECTIFY)
    fail_count = sum(1 for c in checks if c.check_result == QualityCheck.RESULT_FAIL)
    rework_count = sum(1 for c in checks if c.return_rework == 1)

    total_fee_deduction = sum(
        (c.fee_deduction or Decimal('0')) for c in checks
    )

    scores = [float(c.score) for c in checks if c.score]
    avg_score = round(sum(scores) / len(scores), 2) if scores else 0

    return {
        'total_checks': total,
        'pass_count': pass_count,
        'rectify_count': rectify_count,
        'fail_count': fail_count,
        'pass_rate': round(pass_count / total * 100, 2) if total > 0 else 0,
        'rework_count': rework_count,
        'total_fee_deduction': float(total_fee_deduction),
        'avg_score': avg_score,
    }


def get_batch_list(page=1, page_size=20, status=None):
    """
    获取抽检批次列表
    """
    query = CheckBatch.query

    if status is not None:
        query = query.filter(CheckBatch.status == status)

    total = query.count()
    batches = query.order_by(CheckBatch.created_at.desc()) \
        .offset((page - 1) * page_size) \
        .limit(page_size) \
        .all()

    return {
        'total': total,
        'page': page,
        'page_size': page_size,
        'list': [b.to_dict() for b in batches],
    }
