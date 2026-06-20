"""
工单任务管理 API 路由
包含任务创建、分发、提交、完成、退回等全流程操作
"""
from flask import Blueprint, request, jsonify
from app import db
from app.services.task_service import (
    create_task, auto_dispatch_task, manual_dispatch_task,
    submit_task, complete_task, return_task, cancel_task,
    get_task_list, find_best_team
)
from app.models import TaskDispatch

tasks_bp = Blueprint('tasks', __name__)


@tasks_bp.route('', methods=['GET'])
def list_tasks():
    """获取工单列表"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    status = request.args.get('status', type=int)
    case_type = request.args.get('case_type')
    team_id = request.args.get('team_id', type=int)
    keyword = request.args.get('keyword')

    result = get_task_list(
        page=page, page_size=page_size,
        status=status, case_type=case_type,
        team_id=team_id, keyword=keyword
    )

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result
    })


@tasks_bp.route('/<int:task_id>', methods=['GET'])
def get_task_detail(task_id):
    """获取工单详情"""
    task = TaskDispatch.query.get(task_id)
    if not task:
        return jsonify({'code': 404, 'message': '工单不存在'}), 404

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': task.to_dict(include_team=True)
    })


@tasks_bp.route('', methods=['POST'])
def add_task():
    """创建新工单"""
    data = request.get_json()

    required_fields = ['case_title', 'case_type', 'client_name']
    for field in required_fields:
        if field not in data:
            return jsonify({'code': 400, 'message': f'缺少必填字段: {field}'}), 400

    try:
        task = create_task(data)
        db.session.commit()
        return jsonify({
            'code': 0,
            'message': '创建成功',
            'data': task.to_dict()
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'创建失败: {str(e)}'}), 500


@tasks_bp.route('/<int:task_id>/auto-dispatch', methods=['POST'])
def auto_dispatch(task_id):
    """自动分发工单"""
    try:
        success, message, team = auto_dispatch_task(task_id, assigned_by='system')
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message,
            'data': {
                'team_id': team.id if team else None,
                'team_name': team.team_name if team else None,
            }
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'分发失败: {str(e)}'}), 500


@tasks_bp.route('/<int:task_id>/manual-dispatch', methods=['POST'])
def manual_dispatch(task_id):
    """手动指定团队分发"""
    data = request.get_json()
    team_id = data.get('team_id')
    assigned_by = data.get('assigned_by', 'admin')

    if not team_id:
        return jsonify({'code': 400, 'message': '请指定团队ID'}), 400

    try:
        success, message, team = manual_dispatch_task(task_id, team_id, assigned_by)
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message,
            'data': {
                'team_id': team.id if team else None,
                'team_name': team.team_name if team else None,
            }
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'分发失败: {str(e)}'}), 500


@tasks_bp.route('/best-team', methods=['GET'])
def get_best_team():
    """查询某类案件的最优团队（推荐）"""
    case_type = request.args.get('case_type')
    if not case_type:
        return jsonify({'code': 400, 'message': '请指定案件类型'}), 400

    team = find_best_team(case_type)
    if not team:
        return jsonify({'code': 404, 'message': '没有合适的团队'}), 404

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': team.to_dict()
    })


@tasks_bp.route('/<int:task_id>/submit', methods=['POST'])
def submit(task_id):
    """外包团队提交工单"""
    try:
        success, message = submit_task(task_id)
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'提交失败: {str(e)}'}), 500


@tasks_bp.route('/<int:task_id>/complete', methods=['POST'])
def complete(task_id):
    """确认工单完成"""
    try:
        success, message = complete_task(task_id)
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'操作失败: {str(e)}'}), 500


@tasks_bp.route('/<int:task_id>/return', methods=['POST'])
def return_task_route(task_id):
    """退回工单"""
    data = request.get_json() or {}
    reason = data.get('reason')

    try:
        success, message = return_task(task_id, reason)
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'退回失败: {str(e)}'}), 500


@tasks_bp.route('/<int:task_id>/cancel', methods=['POST'])
def cancel(task_id):
    """取消工单"""
    data = request.get_json() or {}
    reason = data.get('reason')

    try:
        success, message = cancel_task(task_id, reason)
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'取消失败: {str(e)}'}), 500


@tasks_bp.route('/statistics', methods=['GET'])
def task_statistics():
    """工单统计数据"""
    stats = {}

    statuses = {
        'pending': TaskDispatch.STATUS_PENDING,
        'dispatched': TaskDispatch.STATUS_DISPATCHED,
        'submitted': TaskDispatch.STATUS_SUBMITTED,
        'completed': TaskDispatch.STATUS_COMPLETED,
        'returned': TaskDispatch.STATUS_RETURNED,
        'cancelled': TaskDispatch.STATUS_CANCELLED,
    }

    for name, status in statuses.items():
        stats[f'{name}_count'] = TaskDispatch.query.filter_by(status=status).count()

    stats['total_count'] = TaskDispatch.query.count()

    total_fee = db.session.query(db.func.sum(TaskDispatch.service_fee)) \
        .filter(TaskDispatch.service_fee.isnot(None)).scalar() or 0
    total_deduct = db.session.query(db.func.sum(TaskDispatch.deduct_fee)) \
        .filter(TaskDispatch.deduct_fee.isnot(None)).scalar() or 0

    stats['total_service_fee'] = float(total_fee)
    stats['total_deduct_fee'] = float(total_deduct)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': stats
    })
