"""
数据库模型层 - ORM映射
包含所有核心业务表的定义
"""
import json
from datetime import datetime, date
from decimal import Decimal
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import JSON

from app import db


class OutsourceTeam(db.Model):
    """外包团队信息模型"""
    __tablename__ = 'outsource_teams'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True, comment='团队唯一标识ID')
    team_name = db.Column(db.String(100), nullable=False, unique=True, comment='团队名称')
    leader_name = db.Column(db.String(50), nullable=False, comment='团队负责人姓名')
    leader_phone = db.Column(db.String(20), nullable=False, comment='负责人联系电话')
    leader_email = db.Column(db.String(100), comment='负责人电子邮箱')
    specialty_fields = db.Column(JSON, nullable=False, comment='专业领域列表')
    total_lawyers = db.Column(db.Integer, nullable=False, default=1, comment='团队律师总人数')
    current_load = db.Column(db.Integer, nullable=False, default=0, comment='当前处理中案件数量')
    max_load = db.Column(db.Integer, nullable=False, default=10, comment='最大可承载案件数')
    quality_score = db.Column(db.Numeric(3, 2), default=Decimal('5.00'), comment='历史质量评分')
    status = db.Column(db.SmallInteger, nullable=False, default=1, comment='团队状态:1-正常 0-停用')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment='创建时间')
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    tasks = db.relationship('TaskDispatch', backref='team', lazy='dynamic',
                            foreign_keys='TaskDispatch.team_id')

    def to_dict(self):
        return {
            'id': self.id,
            'team_name': self.team_name,
            'leader_name': self.leader_name,
            'leader_phone': self.leader_phone,
            'leader_email': self.leader_email,
            'specialty_fields': self.specialty_fields if isinstance(self.specialty_fields, list)
                                else json.loads(self.specialty_fields) if self.specialty_fields else [],
            'total_lawyers': self.total_lawyers,
            'current_load': self.current_load,
            'max_load': self.max_load,
            'load_ratio': round(self.current_load / self.max_load, 2) if self.max_load > 0 else 0,
            'quality_score': float(self.quality_score) if self.quality_score else None,
            'status': self.status,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None,
        }


class TaskDispatch(db.Model):
    """工单任务分发模型"""
    __tablename__ = 'task_dispatches'

    STATUS_PENDING = 0
    STATUS_DISPATCHED = 1
    STATUS_SUBMITTED = 2
    STATUS_COMPLETED = 3
    STATUS_RETURNED = 4
    STATUS_CANCELLED = 5

    LEVEL_URGENT = 1
    LEVEL_NORMAL = 2
    LEVEL_GENERAL = 3

    id = db.Column(db.Integer, primary_key=True, autoincrement=True, comment='工单唯一标识ID')
    task_no = db.Column(db.String(32), nullable=False, unique=True, comment='工单编号')
    case_title = db.Column(db.String(200), nullable=False, comment='案件标题')
    case_description = db.Column(db.Text, nullable=False, comment='案件详细描述')
    case_type = db.Column(db.String(50), nullable=False, comment='案件类型')
    case_level = db.Column(db.SmallInteger, nullable=False, default=2, comment='案件紧急等级')
    client_name = db.Column(db.String(100), nullable=False, comment='客户名称')
    client_contact = db.Column(db.String(50), comment='客户联系人')
    client_phone = db.Column(db.String(20), comment='客户联系电话')
    team_id = db.Column(db.Integer, db.ForeignKey('outsource_teams.id'), comment='指派的外包团队ID')
    status = db.Column(db.SmallInteger, nullable=False, default=0, comment='工单状态')
    dispatch_time = db.Column(db.DateTime, comment='分发时间')
    deadline_time = db.Column(db.DateTime, nullable=False, comment='要求完成截止时间')
    submit_time = db.Column(db.DateTime, comment='外包方提交时间')
    complete_time = db.Column(db.DateTime, comment='最终确认完成时间')
    service_fee = db.Column(db.Numeric(10, 2), comment='服务费用')
    deduct_fee = db.Column(db.Numeric(10, 2), default=Decimal('0.00'), comment='扣除费用')
    revision_count = db.Column(db.Integer, nullable=False, default=0, comment='修改/退回次数')
    total_work_hours = db.Column(db.Numeric(8, 2), default=Decimal('0.00'), comment='累计工作小时数')
    assigned_by = db.Column(db.String(50), comment='分发操作人')
    remark = db.Column(db.Text, comment='备注说明')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment='创建时间')
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    quality_checks = db.relationship('QualityCheck', backref='task', lazy='dynamic',
                                     cascade='all, delete-orphan')
    work_logs = db.relationship('WorkLog', backref='task', lazy='dynamic',
                                cascade='all, delete-orphan')
    draft_versions = db.relationship('DraftVersion', backref='task', lazy='dynamic',
                                     cascade='all, delete-orphan')

    @property
    def status_desc(self):
        return {
            0: '待分发', 1: '进行中', 2: '已提交',
            3: '已完成', 4: '已退回', 5: '已取消'
        }.get(self.status, '未知')

    @property
    def case_level_desc(self):
        return {1: '紧急', 2: '普通', 3: '一般'}.get(self.case_level, '未知')

    def to_dict(self, include_team=False):
        data = {
            'id': self.id,
            'task_no': self.task_no,
            'case_title': self.case_title,
            'case_description': self.case_description,
            'case_type': self.case_type,
            'case_level': self.case_level,
            'case_level_desc': {1: '紧急', 2: '普通', 3: '一般'}.get(self.case_level, '未知'),
            'client_name': self.client_name,
            'client_contact': self.client_contact,
            'client_phone': self.client_phone,
            'team_id': self.team_id,
            'status': self.status,
            'status_desc': {
                0: '待分发', 1: '进行中', 2: '已提交',
                3: '已完成', 4: '已退回', 5: '已取消'
            }.get(self.status, '未知'),
            'dispatch_time': self.dispatch_time.strftime('%Y-%m-%d %H:%M:%S') if self.dispatch_time else None,
            'deadline_time': self.deadline_time.strftime('%Y-%m-%d %H:%M:%S') if self.deadline_time else None,
            'submit_time': self.submit_time.strftime('%Y-%m-%d %H:%M:%S') if self.submit_time else None,
            'complete_time': self.complete_time.strftime('%Y-%m-%d %H:%M:%S') if self.complete_time else None,
            'service_fee': float(self.service_fee) if self.service_fee else None,
            'deduct_fee': float(self.deduct_fee) if self.deduct_fee else 0.0,
            'revision_count': self.revision_count,
            'total_work_hours': float(self.total_work_hours) if self.total_work_hours else 0.0,
            'assigned_by': self.assigned_by,
            'remark': self.remark,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None,
        }
        if include_team and self.team:
            data['team'] = {
                'id': self.team.id,
                'team_name': self.team.team_name,
                'leader_name': self.team.leader_name,
            }
        return data


class QualityCheck(db.Model):
    """质量抽检模型"""
    __tablename__ = 'quality_checks'

    TYPE_RANDOM = 1
    TYPE_RECHECK = 2
    TYPE_APPEAL = 3

    RESULT_PASS = 1
    RESULT_RECTIFY = 2
    RESULT_FAIL = 3

    id = db.Column(db.Integer, primary_key=True, autoincrement=True, comment='抽检记录ID')
    task_id = db.Column(db.Integer, db.ForeignKey('task_dispatches.id'), nullable=False, comment='关联工单ID')
    check_no = db.Column(db.String(32), nullable=False, unique=True, comment='抽检单号')
    check_type = db.Column(db.SmallInteger, nullable=False, default=1, comment='抽检类型')
    checker_name = db.Column(db.String(50), nullable=False, comment='质检员姓名')
    check_time = db.Column(db.DateTime, nullable=False, default=datetime.now, comment='抽检时间')
    check_result = db.Column(db.SmallInteger, nullable=False, comment='抽检结果')
    score = db.Column(db.Numeric(3, 2), comment='本次抽检评分')
    deduct_items = db.Column(JSON, comment='扣分项列表')
    total_deduct_points = db.Column(db.Numeric(3, 2), default=Decimal('0.00'), comment='累计扣分数')
    improvement_suggestions = db.Column(db.Text, comment='改进建议')
    fee_deduction = db.Column(db.Numeric(10, 2), default=Decimal('0.00'), comment='服务费用扣除金额')
    return_rework = db.Column(db.SmallInteger, nullable=False, default=0, comment='是否退回重做')
    rework_deadline = db.Column(db.DateTime, comment='重做截止时间')
    rework_submit_time = db.Column(db.DateTime, comment='重做提交时间')
    rework_check_time = db.Column(db.DateTime, comment='重做复检时间')
    rework_passed = db.Column(db.SmallInteger, comment='重做是否通过')
    remark = db.Column(db.Text, comment='其他备注')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment='创建时间')
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self, include_task=False):
        data = {
            'id': self.id,
            'task_id': self.task_id,
            'check_no': self.check_no,
            'check_type': self.check_type,
            'check_type_desc': {1: '随机抽检', 2: '定向复检', 3: '申诉复核'}.get(self.check_type, '未知'),
            'checker_name': self.checker_name,
            'check_time': self.check_time.strftime('%Y-%m-%d %H:%M:%S') if self.check_time else None,
            'check_result': self.check_result,
            'check_result_desc': {1: '合格', 2: '不合格需整改', 3: '严重不合格'}.get(self.check_result, '未知'),
            'score': float(self.score) if self.score else None,
            'deduct_items': self.deduct_items if isinstance(self.deduct_items, list)
                            else json.loads(self.deduct_items) if self.deduct_items else [],
            'total_deduct_points': float(self.total_deduct_points) if self.total_deduct_points else 0.0,
            'improvement_suggestions': self.improvement_suggestions,
            'fee_deduction': float(self.fee_deduction) if self.fee_deduction else 0.0,
            'return_rework': self.return_rework,
            'rework_deadline': self.rework_deadline.strftime('%Y-%m-%d %H:%M:%S') if self.rework_deadline else None,
            'rework_submit_time': self.rework_submit_time.strftime('%Y-%m-%d %H:%M:%S') if self.rework_submit_time else None,
            'rework_check_time': self.rework_check_time.strftime('%Y-%m-%d %H:%M:%S') if self.rework_check_time else None,
            'rework_passed': self.rework_passed,
            'remark': self.remark,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
        }
        if include_task and self.task:
            data['task'] = {
                'id': self.task.id,
                'task_no': self.task.task_no,
                'case_title': self.task.case_title,
                'case_type': self.task.case_type,
            }
        return data


class WorkLog(db.Model):
    """工作日志模型"""
    __tablename__ = 'work_logs'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True, comment='日志ID')
    task_id = db.Column(db.Integer, db.ForeignKey('task_dispatches.id'), nullable=False, comment='关联工单ID')
    team_id = db.Column(db.Integer, db.ForeignKey('outsource_teams.id'), nullable=False, comment='提交团队ID')
    log_date = db.Column(db.Date, nullable=False, comment='日志日期')
    work_content = db.Column(db.Text, nullable=False, comment='工作内容描述')
    work_hours = db.Column(db.Numeric(4, 2), nullable=False, comment='工作时长（小时）')
    stage = db.Column(db.String(50), comment='所处阶段')
    operator_name = db.Column(db.String(50), comment='操作律师姓名')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment='创建时间')

    team = db.relationship('OutsourceTeam', backref='work_logs')

    def to_dict(self):
        return {
            'id': self.id,
            'task_id': self.task_id,
            'team_id': self.team_id,
            'team_name': self.team.team_name if self.team else None,
            'log_date': self.log_date.strftime('%Y-%m-%d') if self.log_date else None,
            'work_content': self.work_content,
            'work_hours': float(self.work_hours) if self.work_hours else 0.0,
            'stage': self.stage,
            'operator_name': self.operator_name,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
        }


class DraftVersion(db.Model):
    """草稿版本模型"""
    __tablename__ = 'draft_versions'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True, comment='草稿版本ID')
    task_id = db.Column(db.Integer, db.ForeignKey('task_dispatches.id'), nullable=False, comment='关联工单ID')
    team_id = db.Column(db.Integer, db.ForeignKey('outsource_teams.id'), nullable=False, comment='提交团队ID')
    version_no = db.Column(db.Integer, nullable=False, comment='版本号')
    file_name = db.Column(db.String(200), nullable=False, comment='文件名称')
    file_path = db.Column(db.String(500), nullable=False, comment='文件存储路径')
    file_size = db.Column(db.Integer, comment='文件大小（字节）')
    version_desc = db.Column(db.String(500), comment='版本说明')
    uploader_name = db.Column(db.String(50), comment='上传人')
    upload_time = db.Column(db.DateTime, nullable=False, default=datetime.now, comment='上传时间')
    is_final = db.Column(db.SmallInteger, nullable=False, default=0, comment='是否最终版本')

    team = db.relationship('OutsourceTeam', backref='draft_versions')

    __table_args__ = (
        db.UniqueConstraint('task_id', 'version_no', name='uk_task_version'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'task_id': self.task_id,
            'team_id': self.team_id,
            'team_name': self.team.team_name if self.team else None,
            'version_no': self.version_no,
            'file_name': self.file_name,
            'file_path': self.file_path,
            'file_size': self.file_size,
            'version_desc': self.version_desc,
            'uploader_name': self.uploader_name,
            'upload_time': self.upload_time.strftime('%Y-%m-%d %H:%M:%S') if self.upload_time else None,
            'is_final': self.is_final,
        }


class CheckBatch(db.Model):
    """抽检批次模型"""
    __tablename__ = 'check_batches'

    STATUS_PENDING = 0
    STATUS_PROCESSING = 1
    STATUS_COMPLETED = 2

    id = db.Column(db.Integer, primary_key=True, autoincrement=True, comment='批次ID')
    batch_no = db.Column(db.String(32), nullable=False, unique=True, comment='抽检批次号')
    check_type = db.Column(db.SmallInteger, nullable=False, default=1, comment='抽检类型')
    sampling_ratio = db.Column(db.Numeric(5, 2), nullable=False, comment='抽检比例(%)')
    total_tasks = db.Column(db.Integer, nullable=False, default=0, comment='可抽检案件总数')
    sampled_count = db.Column(db.Integer, nullable=False, default=0, comment='实际抽检数')
    checker_name = db.Column(db.String(50), comment='负责质检员')
    start_date = db.Column(db.Date, nullable=False, comment='抽检起始日期')
    end_date = db.Column(db.Date, nullable=False, comment='抽检结束日期')
    status = db.Column(db.SmallInteger, nullable=False, default=0, comment='批次状态')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, comment='创建时间')

    def to_dict(self):
        return {
            'id': self.id,
            'batch_no': self.batch_no,
            'check_type': self.check_type,
            'check_type_desc': {1: '随机抽检', 2: '专项抽检'}.get(self.check_type, '未知'),
            'sampling_ratio': float(self.sampling_ratio) if self.sampling_ratio else 0.0,
            'total_tasks': self.total_tasks,
            'sampled_count': self.sampled_count,
            'checker_name': self.checker_name,
            'start_date': self.start_date.strftime('%Y-%m-%d') if self.start_date else None,
            'end_date': self.end_date.strftime('%Y-%m-%d') if self.end_date else None,
            'status': self.status,
            'status_desc': {0: '待执行', 1: '抽检中', 2: '已完成'}.get(self.status, '未知'),
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
        }
