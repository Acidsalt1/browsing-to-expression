from models.comment import Comment
from models.position import Position
from services.condition_assignment import get_or_assign_condition
from services.content_filter import filter_comments
from services.experiment_config import EXPERIMENT_CONDITIONS
from services.quantity_control import apply_quantity_limit


def get_user_condition(user_id, topic_id):
    condition_id = get_or_assign_condition(user_id, topic_id)
    return condition_id, EXPERIMENT_CONDITIONS[condition_id]


def get_user_stance(user_id, topic_id):
    position = Position.query.filter_by(topic_id=topic_id, user_id=user_id).first()
    return position.stance if position else None


def can_user_interact(user_id, topic_id):
    condition_id, condition = get_user_condition(user_id, topic_id)
    return condition.get('can_interact', True), condition_id, condition


def get_visible_comment_objects(user_id, topic_id):
    condition_id, condition = get_user_condition(user_id, topic_id)
    user_stance = get_user_stance(user_id, topic_id)
    all_comments = Comment.query.filter_by(topic_id=topic_id).order_by(Comment.created_at).all()
    filtered = filter_comments(user_stance, all_comments, condition, topic_id)
    limited = apply_quantity_limit(filtered['comments'], condition)
    return {
        'condition_id': condition_id,
        'condition_name': condition['name'],
        'position': condition['position'],
        'can_interact': condition.get('can_interact', True),
        'comments': limited['comments'],
        'total_available': limited['total_available'],
        'shown_count': limited['shown_count'],
        'stance_summary': filtered.get('stance_summary'),
    }
