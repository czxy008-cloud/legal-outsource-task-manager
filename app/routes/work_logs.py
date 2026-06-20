"""
工作日志管理 API 路由
"""
from flask import Blueprint, request, jsonify
from app import db
from app.services.work_log_service import (
    add_work_log, get_task_work_logs, get_team_work_logs,
    get_work_log_statistics
)

work_logs_bp = Blueprint('work_logs', __name__)


@work_logs_bp.route('', methods=['GET'])
def list_work_logs():
    """获取工作日志列表（按工单或团队）"""
    task_id = request.args.get('task_id', type=int)
    team_id = request.args.get('team_id', type=int)
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    if task_id:
        result = get_task_work_logs(task_id, page=page, page_size=page_size)
    elif team_id:
        result = get_team_work_logs(team_id, start_date=start_date,
                                    end_date=end_date, page=page, page_size=page_size)
    else:
        return jsonify({'code': 400, 'message': '请指定task_id或team_id'}), 400

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result
    })


@work_logs_bp.route('', methods=['POST'])
def add_log():
    """新增工作日志"""
    data = request.get_json()

    required_fields = ['task_id', 'team_id', 'work_content', 'work_hours']
    for field in required_fields:
        if field not in data:
            return jsonify({'code': 400, 'message': f'缺少必填字段: {field}'}), 400

    try:
        success, message, log = add_work_log(
            data['task_id'], data['team_id'], data
        )
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message,
            'data': log.to_dict()
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'提交失败: {str(e)}'}), 500


@work_logs_bp.route('/statistics', methods=['GET'])
def log_statistics():
    """工作日志统计"""
    task_id = request.args.get('task_id', type=int)
    team_id = request.args.get('team_id', type=int)

    result = get_work_log_statistics(task_id=task_id, team_id=team_id)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result
    })
