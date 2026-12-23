"""
实验条件自动分配模块

当参与者首次进入某话题的实验时，服务端自动分配一个实验条件。
分配策略：平衡分配——选择当前人数最少的条件，保证各组人数均衡。

可通过 ExperimentSetting 表的 'active_conditions' 配置项
控制哪些条件参与分配（默认全部 8 个条件都参与）。
"""

import json
import random
from models import db
from models.participant_condition import ParticipantCondition
from models.experiment_setting import ExperimentSetting
from services.experiment_config import EXPERIMENT_CONDITIONS

# 默认所有条件都参与分配
DEFAULT_ACTIVE_CONDITIONS = list(EXPERIMENT_CONDITIONS.keys())


def get_active_conditions():
    """
    获取当前参与自动分配的条件列表

    从数据库读取 'active_conditions' 配置，如果未设置则返回全部条件。
    返回: list[str]，如 ['A', 'A1', 'B', 'B1']
    """
    value = ExperimentSetting.get('active_conditions')
    if value:
        try:
            conditions = json.loads(value)
            # 验证：只保留有效的条件 ID
            return [c for c in conditions if c in EXPERIMENT_CONDITIONS]
        except (json.JSONDecodeError, TypeError):
            pass
    return DEFAULT_ACTIVE_CONDITIONS


def set_active_conditions(condition_ids):
    """
    设置参与自动分配的条件列表

    参数:
        condition_ids: list[str]，如 ['A', 'A1', 'B', 'B1']
    """
    # 验证：只允许有效的条件 ID
    valid = [c for c in condition_ids if c in EXPERIMENT_CONDITIONS]
    if not valid:
        raise ValueError('至少需要一个有效的实验条件')
    ExperimentSetting.set('active_conditions', json.dumps(valid))


def get_or_assign_condition(user_id, topic_id):
    """
    获取或分配用户在某话题的实验条件

    参数:
        user_id  : 用户ID
        topic_id : 话题ID

    返回:
        str: 实验条件ID（如 'A', 'A1', ..., 'D'）
    """
    # 1. 查看是否已有分配
    existing = ParticipantCondition.query.filter_by(
        user_id=user_id, topic_id=topic_id
    ).first()

    if existing:
        return existing.condition_id

    # 2. 获取参与分配的条件列表
    active = get_active_conditions()

    # 3. 统计各条件当前人数
    condition_counts = {}
    for cond_id in active:
        count = ParticipantCondition.query.filter_by(
            topic_id=topic_id, condition_id=cond_id
        ).count()
        condition_counts[cond_id] = count

    # 4. 找到人数最少的条件（可能有多个并列）
    min_count = min(condition_counts.values())
    min_conditions = [cid for cid, cnt in condition_counts.items() if cnt == min_count]

    # 5. 从最少人数的条件中随机选一个
    chosen = random.choice(min_conditions)

    # 6. 持久化分配结果
    assignment = ParticipantCondition(
        user_id=user_id,
        topic_id=topic_id,
        condition_id=chosen,
    )
    db.session.add(assignment)
    db.session.commit()

    return chosen


def get_condition_stats(topic_id):
    """
    获取某话题各条件的人数统计

    返回: dict，如 {'A': 3, 'A1': 2, ..., 'D': 0}
    """
    active = get_active_conditions()
    stats = {}
    for cond_id in EXPERIMENT_CONDITIONS:
        count = ParticipantCondition.query.filter_by(
            topic_id=topic_id, condition_id=cond_id
        ).count()
        stats[cond_id] = {
            'count': count,
            'name': EXPERIMENT_CONDITIONS[cond_id]['name'],
            'is_active': cond_id in active,
        }
    return stats
