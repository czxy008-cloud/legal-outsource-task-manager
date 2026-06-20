"""
质量抽检管理 API 路由
包含抽检批次、随机抽样、质检结果、重做复检等功能
"""
from flask import Blueprint, request, jsonify
from app import db
from app.services.quality_service import (
    create_check_batch, execute_random_sampling,
    submit_quality_check, submit_rework_check,
    get_check_list, get_check_detail, get_quality_statistics,
    get_batch_list
)
from app.models import QualityCheck

quality_bp = Blueprint('quality', __name__)


@quality_bp.route('/checks', methods=['GET'])
def list_checks():
    """获取抽检记录列表"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    check_result = request.args.get('check_result', type=int)
    check_type = request.args.get('check_type', type=int)
    task_id = request.args.get('task_id', type=int)
    return_rework = request.args.get('return_rework', type=int)

    result = get_check_list(
        page=page, page_size=page_size,
        check_result=check_result, check_type=check_type,
        task_id=task_id, return_rework=return_rework
    )

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result
    })


@quality_bp.route('/checks/<int:check_id>', methods=['GET'])
def get_check(check_id):
    """获取抽检详情"""
    check = get_check_detail(check_id)
    if not check:
        return jsonify({'code': 404, 'message': '抽检记录不存在'}), 404

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': check.to_dict(include_task=True)
    })


@quality_bp.route('/checks/<int:check_id>', methods=['PUT'])
def update_check(check_id):
    """提交/更新质检结果"""
    data = request.get_json()

    if 'check_result' not in data:
        return jsonify({'code': 400, 'message': '请指定抽检结果'}), 400

    try:
        success, message = submit_quality_check(check_id, data)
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


@quality_bp.route('/checks/<int:check_id>/rework-check', methods=['POST'])
def rework_check(check_id):
    """提交重做复检结果"""
    data = request.get_json() or {}
    passed = data.get('passed')

    if passed is None:
        return jsonify({'code': 400, 'message': '请指定复检是否通过'}), 400

    try:
        success, message = submit_rework_check(check_id, passed, data)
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
        return jsonify({'code': 500, 'message': f'复检失败: {str(e)}'}), 500


@quality_bp.route('/batches', methods=['GET'])
def list_batches():
    """获取抽检批次列表"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    status = request.args.get('status', type=int)

    result = get_batch_list(page=page, page_size=page_size, status=status)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result
    })


@quality_bp.route('/batches', methods=['POST'])
def add_batch():
    """创建抽检批次"""
    data = request.get_json()

    required_fields = ['start_date', 'end_date', 'sampling_ratio']
    for field in required_fields:
        if field not in data:
            return jsonify({'code': 400, 'message': f'缺少必填字段: {field}'}), 400

    try:
        success, message, batch = create_check_batch(data)
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message,
            'data': batch.to_dict()
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'创建失败: {str(e)}'}), 500


@quality_bp.route('/batches/<int:batch_id>/execute', methods=['POST'])
def execute_batch(batch_id):
    """执行随机抽样"""
    try:
        success, message, records = execute_random_sampling(batch_id)
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message,
            'data': {
                'sampled_count': len(records),
                'check_ids': [r.id for r in records]
            }
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'抽检失败: {str(e)}'}), 500


@quality_bp.route('/statistics', methods=['GET'])
def statistics():
    """质量统计数据"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = get_quality_statistics(start_date=start_date, end_date=end_date)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result
    })
