"""
草稿版本服务 - 过程留痕监控
记录外包方上传的阶段性草稿，追踪修改次数与版本历史
"""
import os
import uuid
from datetime import datetime
from werkzeug.utils import secure_filename

from app import db
from app.models import DraftVersion, TaskDispatch


ALLOWED_EXTENSIONS = {'doc', 'docx', 'pdf', 'txt', 'xlsx', 'xls', 'zip', 'rar'}


def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return '.' in filename and \
        filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_next_version(task_id):
    """获取工单下一个版本号"""
    max_version = db.session.query(db.func.max(DraftVersion.version_no)) \
        .filter(DraftVersion.task_id == task_id) \
        .scalar()
    return (max_version or 0) + 1


def save_draft_file(file, upload_folder):
    """保存草稿文件到磁盘，返回存储路径"""
    if not file or not allowed_file(file.filename):
        return None, '文件类型不允许'

    filename = secure_filename(file.filename)
    date_folder = datetime.now().strftime('%Y%m')
    save_dir = os.path.join(upload_folder, 'drafts', date_folder)
    os.makedirs(save_dir, exist_ok=True)

    unique_name = f"{uuid.uuid4().hex}_{filename}"
    file_path = os.path.join(save_dir, unique_name)
    file.save(file_path)

    file_size = os.path.getsize(file_path)

    relative_path = os.path.join('drafts', date_folder, unique_name).replace('\\', '/')
    return relative_path, file_size


def upload_draft(task_id, team_id, file, upload_folder, version_desc=None, uploader_name=None, is_final=False):
    """
    上传草稿版本
    记录版本号、文件信息、版本说明
    """
    task = TaskDispatch.query.get(task_id)
    if not task:
        return False, '工单不存在', None

    if task.team_id != team_id:
        return False, '该工单不属于此团队', None

    if task.status not in (TaskDispatch.STATUS_DISPATCHED, TaskDispatch.STATUS_RETURNED):
        return False, '当前工单状态不允许上传草稿', None

    version_no = get_next_version(task_id)

    file_path, file_info = save_draft_file(file, upload_folder)
    if not file_path:
        return False, file_info, None

    file_size = file_info

    draft = DraftVersion(
        task_id=task_id,
        team_id=team_id,
        version_no=version_no,
        file_name=file.filename,
        file_path=file_path,
        file_size=file_size,
        version_desc=version_desc,
        uploader_name=uploader_name,
        upload_time=datetime.now(),
        is_final=1 if is_final else 0,
    )

    db.session.add(draft)
    db.session.flush()

    return True, f'版本 {version_no} 上传成功', draft


def get_task_drafts(task_id, page=1, page_size=20):
    """
    获取工单的所有草稿版本
    """
    query = DraftVersion.query.filter(DraftVersion.task_id == task_id)
    total = query.count()
    drafts = query.order_by(DraftVersion.version_no.desc()) \
        .offset((page - 1) * page_size) \
        .limit(page_size) \
        .all()

    return {
        'total': total,
        'page': page,
        'page_size': page_size,
        'list': [d.to_dict() for d in drafts],
    }


def get_latest_draft(task_id):
    """获取工单最新版本草稿"""
    draft = DraftVersion.query.filter(
        DraftVersion.task_id == task_id
    ).order_by(DraftVersion.version_no.desc()).first()

    return draft


def get_draft_detail(draft_id):
    """获取草稿详情"""
    draft = DraftVersion.query.get(draft_id)
    if not draft:
        return None
    return draft


def get_revision_count(task_id):
    """
    获取工单修改次数（草稿版本数 - 1，首版不计入修改）
    """
    count = DraftVersion.query.filter(DraftVersion.task_id == task_id).count()
    return max(0, count - 1)


def get_draft_statistics(task_id=None, team_id=None):
    """获取草稿统计数据"""
    query = DraftVersion.query

    if task_id:
        query = query.filter(DraftVersion.task_id == task_id)
    if team_id:
        query = query.filter(DraftVersion.team_id == team_id)

    total_drafts = query.count()
    total_size = db.session.query(db.func.sum(DraftVersion.file_size)) \
        .filter(DraftVersion.task_id == task_id if task_id else True) \
        .filter(DraftVersion.team_id == team_id if team_id else True) \
        .scalar() or 0

    return {
        'total_drafts': total_drafts,
        'revision_count': max(0, total_drafts - 1),
        'total_file_size': total_size,
    }
