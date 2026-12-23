from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db
from models.reaction import Reaction
from models.comment import Comment
from services.experiment_access import can_user_interact

ns = Namespace('reactions', description='点赞点踩')


@ns.route('/<int:comment_id>/reactions')
class ReactionList(Resource):
    @jwt_required()
    @ns.expect(ns.model('ReactionCreate', {
        'type': fields.String(required=True, description='like 或 dislike'),
    }))
    def post(self, comment_id):
        """点赞或点踩（需登录）"""
        user_id = int(get_jwt_identity())
        comment = Comment.query.get_or_404(comment_id, description='评论不存在')
        can_interact, condition_id, condition = can_user_interact(user_id, comment.topic_id)
        if not can_interact:
            return {
                'error': '当前实验条件为只读，不能点赞或点踩',
                'condition_id': condition_id,
                'condition_name': condition['name'],
            }, 403

        data = request.get_json()
        reaction_type = data['type']

        if reaction_type not in ('like', 'dislike'):
            return {'error': 'type 必须是 like 或 dislike'}, 400

        # 检查是否已存在
        existing = Reaction.query.filter_by(
            comment_id=comment_id,
            user_id=user_id,
            type=reaction_type,
        ).first()

        if existing:
            return {'message': '已经操作过了'}, 409

        reaction = Reaction(
            comment_id=comment_id,
            user_id=user_id,
            type=reaction_type,
        )
        db.session.add(reaction)
        db.session.commit()
        return {'id': reaction.id, 'type': reaction.type}, 201

    @jwt_required()
    @ns.expect(ns.model('ReactionDelete', {
        'type': fields.String(required=True, description='like 或 dislike'),
    }))
    def delete(self, comment_id):
        """取消点赞或点踩（需登录）"""
        user_id = int(get_jwt_identity())
        comment = Comment.query.get_or_404(comment_id, description='评论不存在')
        can_interact, condition_id, condition = can_user_interact(user_id, comment.topic_id)
        if not can_interact:
            return {
                'error': '当前实验条件为只读，不能取消互动',
                'condition_id': condition_id,
                'condition_name': condition['name'],
            }, 403

        data = request.get_json()
        reaction = Reaction.query.filter_by(
            comment_id=comment_id,
            user_id=user_id,
            type=data['type'],
        ).first()

        if not reaction:
            return {'error': '未找到该记录'}, 404

        db.session.delete(reaction)
        db.session.commit()
        return {'message': '已取消'}, 200
