"""
草稿版本管理 API 路由
"""
import os
from flask import Blueprint, request, jsonify, current_app, send_from_directory
from app import db
from app.services.draft_service import (
    upload_draft, get_task_drafts, get_latest_draft,
    get_draft_detail, get_revision_count, get_draft_statistics
)
from app.models import DraftVersion

drafts_bp = Blueprint('drafts', __name__)


@drafts_bp.route('', methods=['GET'])
def list_drafts():
    """获取工单草稿列表"""
    task_id = request.args.get('task_id', type=int)
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)

    if not task_id:
        return jsonify({'code': 400, 'message': '请指定task_id'}), 400

    result = get_task_drafts(task_id, page=page, page_size=page_size)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result
    })


@drafts_bp.route('/<int:draft_id>', methods=['GET'])
def get_draft(draft_id):
    """获取草稿详情"""
    draft = get_draft_detail(draft_id)
    if not draft:
        return jsonify({'code': 404, 'message': '草稿不存在'}), 404

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': draft.to_dict()
    })


@drafts_bp.route('/upload', methods=['POST'])
def upload():
    """上传草稿文件"""
    if 'file' not in request.files:
        return jsonify({'code': 400, 'message': '请上传文件'}), 400

    file = request.files['file']
    task_id = request.form.get('task_id', type=int)
    team_id = request.form.get('team_id', type=int)
    version_desc = request.form.get('version_desc')
    uploader_name = request.form.get('uploader_name')
    is_final = request.form.get('is_final', '0') == '1'

    if not task_id or not team_id:
        return jsonify({'code': 400, 'message': '请指定task_id和team_id'}), 400

    upload_folder = current_app.config['UPLOAD_FOLDER']

    try:
        success, message, draft = upload_draft(
            task_id=task_id,
            team_id=team_id,
            file=file,
            upload_folder=upload_folder,
            version_desc=version_desc,
            uploader_name=uploader_name,
            is_final=is_final,
        )
        if not success:
            db.session.rollback()
            return jsonify({'code': 400, 'message': message}), 400

        db.session.commit()
        return jsonify({
            'code': 0,
            'message': message,
            'data': draft.to_dict()
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'上传失败: {str(e)}'}), 500


@drafts_bp.route('/<int:draft_id>/download', methods=['GET'])
def download_draft(draft_id):
    """下载草稿文件"""
    draft = get_draft_detail(draft_id)
    if not draft:
        return jsonify({'code': 404, 'message': '草稿不存在'}), 404

    upload_folder = current_app.config['UPLOAD_FOLDER']
    file_path = os.path.join(upload_folder, draft.file_path)

    if not os.path.exists(file_path):
        return jsonify({'code': 404, 'message': '文件不存在'}), 404

    directory = os.path.dirname(file_path)
    filename = os.path.basename(file_path)

    return send_from_directory(directory, filename, as_attachment=True,
                               download_name=draft.file_name)


@drafts_bp.route('/latest', methods=['GET'])
def latest_draft():
    """获取工单最新草稿"""
    task_id = request.args.get('task_id', type=int)
    if not task_id:
        return jsonify({'code': 400, 'message': '请指定task_id'}), 400

    draft = get_latest_draft(task_id)
    if not draft:
        return jsonify({'code': 404, 'message': '暂无草稿'}), 404

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': draft.to_dict()
    })


@drafts_bp.route('/revision-count', methods=['GET'])
def revision_count():
    """获取工单修改次数"""
    task_id = request.args.get('task_id', type=int)
    if not task_id:
        return jsonify({'code': 400, 'message': '请指定task_id'}), 400

    count = get_revision_count(task_id)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': {
            'task_id': task_id,
            'revision_count': count,
        }
    })


@drafts_bp.route('/statistics', methods=['GET'])
def draft_statistics():
    """草稿统计数据"""
    task_id = request.args.get('task_id', type=int)
    team_id = request.args.get('team_id', type=int)

    result = get_draft_statistics(task_id=task_id, team_id=team_id)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result
    })
