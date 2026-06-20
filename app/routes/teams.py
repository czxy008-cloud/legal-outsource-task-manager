"""
外包团队管理 API 路由
"""
from flask import Blueprint, request, jsonify
from app import db
from app.services.team_service import (
    create_team, update_team, get_team, get_team_list,
    get_all_active_teams, delete_team
)

teams_bp = Blueprint('teams', __name__)


@teams_bp.route('', methods=['GET'])
def list_teams():
    """获取团队列表"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    status = request.args.get('status', type=int)
    keyword = request.args.get('keyword')
    specialty = request.args.get('specialty')

    result = get_team_list(page=page, page_size=page_size,
                           status=status, keyword=keyword, specialty=specialty)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result
    })


@teams_bp.route('/active', methods=['GET'])
def list_active_teams():
    """获取所有正常状态的团队"""
    teams = get_all_active_teams()
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': [t.to_dict() for t in teams]
    })


@teams_bp.route('/<int:team_id>', methods=['GET'])
def get_team_detail(team_id):
    """获取团队详情"""
    team = get_team(team_id)
    if not team:
        return jsonify({'code': 404, 'message': '团队不存在'}), 404

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': team.to_dict()
    })


@teams_bp.route('', methods=['POST'])
def add_team():
    """新增团队"""
    data = request.get_json()

    required_fields = ['team_name', 'leader_name', 'leader_phone']
    for field in required_fields:
        if field not in data:
            return jsonify({'code': 400, 'message': f'缺少必填字段: {field}'}), 400

    try:
        team = create_team(data)
        db.session.commit()
        return jsonify({
            'code': 0,
            'message': '创建成功',
            'data': team.to_dict()
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'创建失败: {str(e)}'}), 500


@teams_bp.route('/<int:team_id>', methods=['PUT'])
def edit_team(team_id):
    """更新团队信息"""
    data = request.get_json()

    try:
        team = update_team(team_id, data)
        if not team:
            return jsonify({'code': 404, 'message': '团队不存在'}), 404

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': '更新成功',
            'data': team.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'更新失败: {str(e)}'}), 500


@teams_bp.route('/<int:team_id>', methods=['DELETE'])
def remove_team(team_id):
    """删除团队（停用）"""
    try:
        success = delete_team(team_id)
        if not success:
            return jsonify({'code': 404, 'message': '团队不存在'}), 404

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': '删除成功'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'删除失败: {str(e)}'}), 500
