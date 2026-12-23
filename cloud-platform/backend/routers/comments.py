from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db
from models.comment import Comment
from services.experiment_access import can_user_interact, get_visible_comment_objects

ns = Namespace('comments', description='评论管理')


def comment_to_dict(c):
    return {
        'id': c.id,
        'user_id': c.user_id,
        'content': c.content,
        'stance': c.stance,
        'is_agent': c.is_agent,
        'agent_profile_id': c.agent_profile_id,
        'parent_id': c.parent_id,
        'created_at': c.created_at.isoformat(),
        'like_count': len([r for r in c.reactions if r.type == 'like']),
        'dislike_count': len([r for r in c.reactions if r.type == 'dislike']),
    }


def build_comment_tree(comments):
    """把扁平评论列表转成树形结构"""
    comment_map = {}
    for c in comments:
        comment_map[c.id] = {
            'id': c.id,
            'user_id': c.user_id,
            'content': c.content,
            'stance': c.stance,
            'is_agent': c.is_agent,
            'agent_profile_id': c.agent_profile_id,
            'parent_id': c.parent_id,
            'reply_to_user_id': None,
            'created_at': c.created_at.isoformat(),
            'like_count': len([r for r in c.reactions if r.type == 'like']),
            'dislike_count': len([r for r in c.reactions if r.type == 'dislike']),
            'replies': [],
        }

    # 填充 reply_to_user_id：回复的父评论是谁发的
    for c in comments:
        if c.parent_id and c.parent_id in comment_map:
            comment_map[c.id]['reply_to_user_id'] = comment_map[c.parent_id]['user_id']

    # 构建树：把回复挂到父评论的 replies 下
    roots = []
    for c in comments:
        node = comment_map[c.id]
        if c.parent_id is None:
            roots.append(node)
        else:
            parent = comment_map.get(c.parent_id)
            if parent:
                parent['replies'].append(node)

    return roots


@ns.route('/<int:topic_id>/comments')
class CommentList(Resource):
    def get(self, topic_id):
        """获取某话题下的评论树"""
        comments = Comment.query.filter_by(topic_id=topic_id).order_by(Comment.created_at).all()
        return build_comment_tree(comments)

    @jwt_required()
    @ns.expect(ns.model('CommentCreate', {
        'content': fields.String(required=True, description='评论内容'),
        'parent_id': fields.Integer(default=None, description='父评论ID（回复时填写）'),
        'stance': fields.String(default=None, description='评论立场 support/oppose/neutral'),
    }))
    def post(self, topic_id):
        """发表评论或回复（需登录）"""
        user_id = int(get_jwt_identity())
        can_interact, condition_id, condition = can_user_interact(user_id, topic_id)
        if not can_interact:
            return {
                'error': '当前实验条件为只读，不能发表评论或回复',
                'condition_id': condition_id,
                'condition_name': condition['name'],
            }, 403

        data = request.get_json()
        stance = data.get('stance')
        if stance is not None and stance not in ('support', 'oppose', 'neutral'):
            return {'error': 'stance 必须是 support/oppose/neutral'}, 400
        comment = Comment(
            topic_id=topic_id,
            user_id=user_id,
            content=data['content'],
            parent_id=data.get('parent_id'),
            stance=stance,
        )
        db.session.add(comment)
        db.session.commit()
        return {'id': comment.id, 'content': comment.content, 'stance': comment.stance}, 201


@ns.route('/<int:topic_id>/comments/<int:comment_id>/context')
class CommentContext(Resource):
    @jwt_required()
    def get(self, topic_id, comment_id):
        """
        获取某条评论及其周边上下文。
        用于 Agent 像真人一样点进评论查看，不绕过当前实验条件的可见性。
        """
        user_id = int(get_jwt_identity())
        feed = get_visible_comment_objects(user_id, topic_id)
        visible_comments = feed['comments']
        visible_ids = {c.id for c in visible_comments}
        target = Comment.query.filter_by(id=comment_id, topic_id=topic_id).first()
        if not target:
            return {'error': '评论不存在'}, 404
        if target.id not in visible_ids:
            return {
                'error': '该评论在当前实验条件下不可见',
                'condition_id': feed['condition_id'],
                'condition_name': feed['condition_name'],
            }, 403

        parent_chain = []
        parent = target.parent
        while parent:
            if parent.id in visible_ids:
                parent_chain.insert(0, comment_to_dict(parent))
            parent = parent.parent

        sibling_query = Comment.query.filter_by(topic_id=topic_id, parent_id=target.parent_id).order_by(Comment.created_at)
        siblings = [comment_to_dict(c) for c in sibling_query.all() if c.id in visible_ids and c.id != target.id]

        child_query = Comment.query.filter_by(topic_id=topic_id, parent_id=target.id).order_by(Comment.created_at)
        child_replies = [comment_to_dict(c) for c in child_query.all() if c.id in visible_ids]

        return {
            'condition': {
                'id': feed['condition_id'],
                'name': feed['condition_name'],
                'position': feed['position'],
                'can_interact': feed['can_interact'],
                'total_available': feed['total_available'],
                'shown_count': feed['shown_count'],
            },
            'target_comment': comment_to_dict(target),
            'parent_chain': parent_chain,
            'sibling_comments': siblings[:10],
            'child_replies': child_replies[:20],
            'stance_summary': feed.get('stance_summary'),
        }
