import json
import random
from datetime import datetime, timedelta

from sqlalchemy import func

from models import db
from models.experiment_setting import ExperimentSetting
from models.study import ParticipantCommentOrder, StudyComment, StudyParticipant


INTERACTIONS = ('readonly', 'light', 'deep')
AGGREGATIONS = ('normal', 'concordant', 'counter')
ALL_CONDITIONS = tuple((interaction, aggregation) for interaction in INTERACTIONS for aggregation in AGGREGATIONS)

DEFAULT_SETTINGS = {
    'experiment_version': '3x3-mvp-1.0',
    'discussion_duration_seconds': 300,
    # 评论区时长是上限，不是强制停留时间；默认允许提前完成。
    'minimum_dwell_seconds': 75,
    'minimum_scroll_depth': 60,
    'minimum_exposure_count': 3,
    'deep_comment_min_chars': 20,
    'neutral_unable_rule': 'normal_only',
    'active_conditions': [f'{i}__{a}' for i, a in ALL_CONDITIONS],
}


def utcnow():
    return datetime.utcnow()


def get_settings():
    settings = dict(DEFAULT_SETTINGS)
    raw = ExperimentSetting.get('study_3x3_settings')
    if raw:
        try:
            settings.update(json.loads(raw))
        except (TypeError, ValueError):
            pass
    return settings


def update_settings(values):
    settings = get_settings()
    allowed = set(DEFAULT_SETTINGS)
    for key, value in values.items():
        if key in allowed:
            settings[key] = value

    for key in ('discussion_duration_seconds', 'minimum_dwell_seconds', 'minimum_exposure_count', 'deep_comment_min_chars'):
        settings[key] = max(0, int(settings[key]))
    settings['minimum_dwell_seconds'] = min(
        settings['minimum_dwell_seconds'],
        settings['discussion_duration_seconds'],
    )
    settings['minimum_scroll_depth'] = min(100, max(0, float(settings['minimum_scroll_depth'])))
    if settings['neutral_unable_rule'] not in ('normal_only', 'include_exclude_main'):
        raise ValueError('neutral_unable_rule 无效')
    valid_ids = {f'{i}__{a}' for i, a in ALL_CONDITIONS}
    active = list(dict.fromkeys(settings.get('active_conditions') or []))
    if not active or any(item not in valid_ids for item in active):
        raise ValueError('active_conditions 必须至少包含一个有效的3×3条件')
    settings['active_conditions'] = active
    ExperimentSetting.set('study_3x3_settings', json.dumps(settings, ensure_ascii=False))
    return settings


def attitude_direction(initial_attitude, forced_direction=None):
    score = int(initial_attitude)
    if score < 4:
        return 'oppose', False
    if score > 4:
        return 'support', False
    if forced_direction in ('support', 'oppose'):
        return forced_direction, False
    if forced_direction == 'unable':
        return None, True
    raise ValueError('Q3为中立时必须回答强制倾向题')


def assign_condition(participant):
    if participant.interaction_condition and participant.aggregation_condition:
        return participant.interaction_condition, participant.aggregation_condition

    settings = get_settings()
    direction, unable = attitude_direction(participant.initial_attitude, participant.forced_attitude_direction)
    active = []
    for condition_id in settings['active_conditions']:
        interaction, aggregation = condition_id.split('__', 1)
        if unable and settings['neutral_unable_rule'] == 'normal_only' and aggregation != 'normal':
            continue
        active.append((interaction, aggregation))
    if not active:
        raise ValueError('当前没有适用于该参与者的开放条件')

    count_rows = (
        db.session.query(
            StudyParticipant.interaction_condition,
            StudyParticipant.aggregation_condition,
            func.count(StudyParticipant.id),
        )
        .filter(
            StudyParticipant.topic_id == participant.topic_id,
            StudyParticipant.assignment_time.isnot(None),
            StudyParticipant.is_test == participant.is_test,
        )
        .group_by(StudyParticipant.interaction_condition, StudyParticipant.aggregation_condition)
        .all()
    )
    counts = {(interaction, aggregation): count for interaction, aggregation, count in count_rows}
    min_count = min(counts.get(item, 0) for item in active)
    candidates = [item for item in active if counts.get(item, 0) == min_count]
    interaction, aggregation = random.choice(candidates)
    participant.interaction_condition = interaction
    participant.aggregation_condition = aggregation
    participant.assignment_time = utcnow()
    participant.exclude_main_analysis = bool(unable and settings['neutral_unable_rule'] == 'include_exclude_main')
    return interaction, aggregation


def _descendants(parent, children_by_parent):
    result = []
    children = sorted(children_by_parent.get(parent.id, []), key=lambda c: (c.normal_rank, c.id))
    for child in children:
        result.append(child)
        result.extend(_descendants(child, children_by_parent))
    return result


def generate_fixed_order(participant):
    existing = ParticipantCommentOrder.query.filter_by(participant_fk=participant.id).order_by(
        ParticipantCommentOrder.displayed_rank
    ).all()
    if existing:
        return existing

    comments = StudyComment.query.filter_by(topic_id=participant.topic_id, is_active=True).all()
    if not comments:
        # 预置评论池是可选项。零评论议题仍可正常进入实验流程。
        return []
    roots = [comment for comment in comments if comment.parent_id is None]
    children_by_parent = {}
    for comment in comments:
        if comment.parent_id is not None:
            children_by_parent.setdefault(comment.parent_id, []).append(comment)

    direction, unable = attitude_direction(participant.initial_attitude, participant.forced_attitude_direction)
    aggregation = participant.aggregation_condition
    if aggregation == 'normal' or not direction:
        priority = {'support': 0, 'neutral': 0, 'oppose': 0}
        roots.sort(key=lambda c: (c.normal_rank, c.id))
    else:
        opposite = 'oppose' if direction == 'support' else 'support'
        first = direction if aggregation == 'concordant' else opposite
        last = opposite if aggregation == 'concordant' else direction
        priority = {first: 0, 'neutral': 1, last: 2}
        roots.sort(key=lambda c: (priority.get(c.stance, 1), c.normal_rank, c.id))

    ordered = []
    for root in roots:
        ordered.append(root)
        ordered.extend(_descendants(root, children_by_parent))

    for rank, comment in enumerate(ordered, 1):
        db.session.add(ParticipantCommentOrder(
            participant_fk=participant.id,
            comment_id=comment.id,
            displayed_rank=rank,
            aggregation_condition=participant.aggregation_condition,
            stance=comment.stance,
        ))
    db.session.flush()
    return ParticipantCommentOrder.query.filter_by(participant_fk=participant.id).order_by(
        ParticipantCommentOrder.displayed_rank
    ).all()


def begin_discussion(participant):
    settings = get_settings()
    now = utcnow()
    participant.discussion_started_at = now
    participant.discussion_ends_at = now + timedelta(seconds=settings['discussion_duration_seconds'])
    participant.active_discussion_ms = 0
    participant.experiment_status = 'discussion'


def capabilities(participant):
    has_comments = ParticipantCommentOrder.query.filter_by(participant_fk=participant.id).first() is not None
    return {
        'can_react': has_comments and participant.interaction_condition == 'light',
        'can_comment': participant.interaction_condition == 'deep',
        'task_message': ('该议题没有预置评论，请阅读议题内容后按提示继续。' if not has_comments else {
            'readonly': '请浏览评论区。',
            'light': '请浏览评论，并至少对一条评论进行点赞或点踩。',
            'deep': '请浏览评论，并在参与后测前发表一条能够表达您真实看法的评论。',
        }[participant.interaction_condition]),
    }


def task_validation(participant, reaction_count, authored_comment_count):
    settings = get_settings()
    elapsed = max(0, (participant.active_discussion_ms or 0) / 1000)
    failures = []
    available_comment_count = ParticipantCommentOrder.query.filter_by(participant_fk=participant.id).count()
    if elapsed < settings['minimum_dwell_seconds']:
        failures.append('请继续浏览评论区后再进入下一步。')
    if available_comment_count and participant.max_scroll_depth < settings['minimum_scroll_depth']:
        failures.append('请继续向下浏览更多评论。')
    if available_comment_count and participant.interaction_condition == 'readonly' and participant.exposed_comment_count < settings['minimum_exposure_count']:
        failures.append('请继续浏览评论区后再进入下一步。')
    if available_comment_count and participant.interaction_condition == 'light' and reaction_count < 1:
        failures.append('请至少对一条评论进行点赞或点踩。')
    if participant.interaction_condition == 'deep' and authored_comment_count < 1:
        failures.append('请先发表一条评论。')
    return not failures, list(dict.fromkeys(failures))
