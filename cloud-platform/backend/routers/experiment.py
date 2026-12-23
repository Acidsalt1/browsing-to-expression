import json
from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db
from models.comment import Comment
from models.position import Position
from models.exposure import Exposure
from models.participant_condition import ParticipantCondition
from services.experiment_config import EXPERIMENT_CONDITIONS
from services.content_filter import filter_comments
from services.quantity_control import apply_quantity_limit
from services.condition_assignment import (
    get_or_assign_condition,
    get_active_conditions,
    set_active_conditions,
    get_condition_stats,
)

ns = Namespace('experiment', description='实验控制')


def comment_to_dict(c):
    """将 Comment 对象转为前端可用的字典"""
    return {
        'id': c.id,
        'user_id': c.user_id,
        'content': c.content,
        'parent_id': c.parent_id,
        'created_at': c.created_at.isoformat(),
    }


@ns.route('/topic/<int:topic_id>/assign')
class ConditionAssign(Resource):
    @jwt_required()
    def get(self, topic_id):
        """获取/分配当前用户在某话题的实验条件"""
        user_id = int(get_jwt_identity())
        condition_id = get_or_assign_condition(user_id, topic_id)
        condition = EXPERIMENT_CONDITIONS[condition_id]
        return {
            'condition_id': condition_id,
            'condition_name': condition['name'],
        }


@ns.route('/topic/<int:topic_id>/feed')
class ExperimentFeedAuto(Resource):
    @jwt_required()
    def get(self, topic_id):
        """
        获取实验条件下的评论展示列表（自动分配条件）
        这是参与者使用的主接口：自动获取已分配条件并返回过滤后的评论
        """
        user_id = int(get_jwt_identity())

        # 1. 获取/分配条件
        condition_id = get_or_assign_condition(user_id, topic_id)
        condition = EXPERIMENT_CONDITIONS[condition_id]

        # 2. 获取用户立场
        position = Position.query.filter_by(topic_id=topic_id, user_id=user_id).first()
        user_stance = position.stance if position else None

        # 3. 获取该话题所有评论
        all_comments = Comment.query.filter_by(topic_id=topic_id).order_by(Comment.created_at).all()

        # 4. 内容过滤（质）
        filtered = filter_comments(user_stance, all_comments, condition, topic_id)

        # 5. 数量限制（量）
        limited = apply_quantity_limit(filtered['comments'], condition)

        # 6. 记录 Exposure
        comment_ids = [c.id for c in limited['comments']]
        exposure = Exposure(
            user_id=user_id,
            topic_id=topic_id,
            condition_id=condition_id,
            comment_ids=json.dumps(comment_ids),
        )
        db.session.add(exposure)
        db.session.commit()

        # 7. 返回结果
        return {
            'condition_id': condition_id,
            'condition_name': condition['name'],
            'position': condition['position'],
            'can_interact': condition['can_interact'],
            'show_global_stats': condition['show_global_stats'],
            'user_stance': user_stance,
            'comments': [comment_to_dict(c) for c in limited['comments']],
            'total_available': limited['total_available'],
            'shown_count': limited['shown_count'],
            'time_limit': limited['time_limit'],
            'stance_summary': filtered.get('stance_summary'),
            'exposure_id': exposure.id,
        }


@ns.route('/<string:condition_id>/topic/<int:topic_id>/feed')
class ExperimentFeedManual(Resource):
    def get(self, condition_id, topic_id):
        """
        手动指定条件查看 feed（研究者/调试用）
        参与者应使用 /topic/<topic_id>/feed 自动分配版本
        """
        condition = EXPERIMENT_CONDITIONS.get(condition_id)
        if not condition:
            return {'error': f'未知实验条件: {condition_id}'}, 400

        user_id = request.args.get('user_id', 1, type=int)
        position = Position.query.filter_by(topic_id=topic_id, user_id=user_id).first()
        user_stance = position.stance if position else None

        all_comments = Comment.query.filter_by(topic_id=topic_id).order_by(Comment.created_at).all()
        filtered = filter_comments(user_stance, all_comments, condition, topic_id)
        limited = apply_quantity_limit(filtered['comments'], condition)

        comment_ids = [c.id for c in limited['comments']]
        exposure = Exposure(
            user_id=user_id,
            topic_id=topic_id,
            condition_id=condition_id,
            comment_ids=json.dumps(comment_ids),
        )
        db.session.add(exposure)
        db.session.commit()

        return {
            'condition_id': condition_id,
            'condition_name': condition['name'],
            'position': condition['position'],
            'can_interact': condition['can_interact'],
            'show_global_stats': condition['show_global_stats'],
            'user_stance': user_stance,
            'comments': [comment_to_dict(c) for c in limited['comments']],
            'total_available': limited['total_available'],
            'shown_count': limited['shown_count'],
            'time_limit': limited['time_limit'],
            'stance_summary': filtered.get('stance_summary'),
            'exposure_id': exposure.id,
        }


@ns.route('/topic/<int:topic_id>/position')
class ExperimentPosition(Resource):
    @jwt_required()
    def post(self, topic_id):
        """提交/更新用户立场（需登录）"""
        user_id = int(get_jwt_identity())
        data = request.get_json()
        stance = data.get('stance')

        if stance not in ('support', 'oppose', 'neutral'):
            return {'error': 'stance 必须是 support/oppose/neutral'}, 400

        position = Position.query.filter_by(topic_id=topic_id, user_id=user_id).first()
        if position:
            position.stance = stance
        else:
            position = Position(topic_id=topic_id, user_id=user_id, stance=stance)
            db.session.add(position)

        db.session.commit()
        return {'id': position.id, 'stance': position.stance}, 201

    @jwt_required()
    def get(self, topic_id):
        """获取用户立场（需登录）"""
        user_id = int(get_jwt_identity())
        position = Position.query.filter_by(topic_id=topic_id, user_id=user_id).first()
        if not position:
            return {'stance': None}
        return {'stance': position.stance}


@ns.route('/<int:exposure_id>/time')
class ExposureTime(Resource):
    def put(self, exposure_id):
        """更新用户停留时间"""
        data = request.get_json()
        exposure = Exposure.query.get_or_404(exposure_id)
        exposure.time_spent = data.get('time_spent', 0)
        db.session.commit()
        return {'message': '已更新'}


# ============================================================
# 研究者管理接口：条件开关 & 统计
# ============================================================

@ns.route('/settings/active-conditions')
class ActiveConditions(Resource):
    def get(self):
        """获取当前参与自动分配的条件列表"""
        active = get_active_conditions()
        all_conditions = []
        for cond_id, cond in EXPERIMENT_CONDITIONS.items():
            all_conditions.append({
                'id': cond_id,
                'name': cond['name'],
                'is_active': cond_id in active,
            })
        return {
            'active_conditions': active,
            'all_conditions': all_conditions,
        }

    @ns.expect(ns.model('ActiveConditionsUpdate', {
        'condition_ids': fields.List(fields.String, required=True, description='参与分配的条件ID列表'),
    }))
    def put(self):
        """设置参与自动分配的条件列表（研究者用）"""
        data = request.get_json()
        condition_ids = data.get('condition_ids', [])
        try:
            set_active_conditions(condition_ids)
            return {
                'message': '更新成功',
                'active_conditions': get_active_conditions(),
            }
        except ValueError as e:
            return {'error': str(e)}, 400


@ns.route('/stats/topic/<int:topic_id>')
class ConditionStats(Resource):
    def get(self, topic_id):
        """获取某话题各条件的人数统计"""
        stats = get_condition_stats(topic_id)
        total = sum(s['count'] for s in stats.values())
        return {
            'topic_id': topic_id,
            'total_participants': total,
            'conditions': stats,
        }
