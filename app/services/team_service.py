"""
外包团队服务
"""
import json
from decimal import Decimal

from app import db
from app.models import OutsourceTeam


def create_team(data):
    """创建外包团队"""
    specialty_fields = data.get('specialty_fields', [])
    if isinstance(specialty_fields, str):
        try:
            specialty_fields = json.loads(specialty_fields)
        except json.JSONDecodeError:
            specialty_fields = [specialty_fields]

    team = OutsourceTeam(
        team_name=data['team_name'],
        leader_name=data['leader_name'],
        leader_phone=data['leader_phone'],
        leader_email=data.get('leader_email'),
        specialty_fields=specialty_fields,
        total_lawyers=data.get('total_lawyers', 1),
        current_load=0,
        max_load=data.get('max_load', 10),
        quality_score=Decimal(str(data.get('quality_score', 5.0))),
        status=data.get('status', 1),
    )

    db.session.add(team)
    db.session.flush()

    return team


def update_team(team_id, data):
    """更新外包团队信息"""
    team = OutsourceTeam.query.get(team_id)
    if not team:
        return None

    if 'team_name' in data:
        team.team_name = data['team_name']
    if 'leader_name' in data:
        team.leader_name = data['leader_name']
    if 'leader_phone' in data:
        team.leader_phone = data['leader_phone']
    if 'leader_email' in data:
        team.leader_email = data['leader_email']
    if 'specialty_fields' in data:
        specialty_fields = data['specialty_fields']
        if isinstance(specialty_fields, str):
            try:
                specialty_fields = json.loads(specialty_fields)
            except json.JSONDecodeError:
                specialty_fields = [specialty_fields]
        team.specialty_fields = specialty_fields
    if 'total_lawyers' in data:
        team.total_lawyers = data['total_lawyers']
    if 'max_load' in data:
        team.max_load = data['max_load']
    if 'quality_score' in data:
        team.quality_score = Decimal(str(data['quality_score']))
    if 'status' in data:
        team.status = data['status']

    db.session.flush()

    return team


def get_team(team_id):
    """获取团队详情"""
    return OutsourceTeam.query.get(team_id)


def get_team_list(page=1, page_size=20, status=None, keyword=None, specialty=None):
    """
    分页查询团队列表
    specialty: 按专业领域筛选，支持包含匹配
    """
    query = OutsourceTeam.query

    if status is not None:
        query = query.filter(OutsourceTeam.status == status)

    if keyword:
        query = query.filter(
            db.or_(
                OutsourceTeam.team_name.like(f'%{keyword}%'),
                OutsourceTeam.leader_name.like(f'%{keyword}%'),
            )
        )

    all_teams = query.order_by(OutsourceTeam.id.desc()).all()

    if specialty:
        filtered_teams = []
        for team in all_teams:
            fields = team.specialty_fields
            if isinstance(fields, str):
                try:
                    fields = json.loads(fields)
                except (json.JSONDecodeError, TypeError):
                    fields = []
            if not isinstance(fields, list):
                fields = []
            matched = False
            for field in fields:
                if specialty == field or specialty in field or field in specialty:
                    matched = True
                    break
            if matched:
                filtered_teams.append(team)
        all_teams = filtered_teams

    total = len(all_teams)
    start = (page - 1) * page_size
    end = start + page_size
    teams = all_teams[start:end]

    return {
        'total': total,
        'page': page,
        'page_size': page_size,
        'list': [t.to_dict() for t in teams],
    }


def get_all_active_teams():
    """获取所有正常状态的团队"""
    return OutsourceTeam.query.filter(OutsourceTeam.status == 1).all()


def delete_team(team_id):
    """删除团队（软删除，实际是停用）"""
    team = OutsourceTeam.query.get(team_id)
    if not team:
        return False

    team.status = 0
    db.session.flush()

    return True
