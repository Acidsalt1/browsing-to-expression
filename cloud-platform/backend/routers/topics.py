from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from models import db
from models.topic import Topic
from models.comment import Comment
from models.reaction import Reaction
from models.study import StudyComment
from services.auth_helpers import get_current_user

ns = Namespace('topics', description='话题管理')

# API 文档中显示的数据格式
topic_model = ns.model('Topic', {
    'id': fields.Integer,
    'title': fields.String,
    'description': fields.String,
    'domain': fields.String,
    'stance_anchor': fields.String,
    'comment_count': fields.Integer,
    'like_count': fields.Integer,
    'created_at': fields.DateTime,
})


@ns.route('')
class TopicList(Resource):
    def get(self):
        """获取话题列表，支持排序和搜索"""
        sort = request.args.get('sort', 'recommend')
        search = request.args.get('search', '').strip()

        # 基础查询
        query = Topic.query

        # 搜索过滤
        if search:
            query = query.filter(
                db.or_(
                    Topic.title.contains(search),
                    Topic.description.contains(search),
                )
            )

        # 评论材料是可选的；只有标题和简介的议题也应立即出现在参与者首页。
        comment_count_sub = (
            db.session.query(StudyComment.topic_id, func.count(StudyComment.id).label('cnt'))
            .filter(StudyComment.is_active.is_(True))
            .group_by(StudyComment.topic_id)
            .subquery()
        )

        # 首页热度只使用研究者导入的固定点赞数，不受参与者操作影响。
        like_count_sub = (
            db.session.query(StudyComment.topic_id, func.sum(StudyComment.fixed_like_count).label('cnt'))
            .filter(StudyComment.is_active.is_(True))
            .group_by(StudyComment.topic_id)
            .subquery()
        )

        # 主查询，左连接子查询
        query = (
            query
            .outerjoin(comment_count_sub, Topic.id == comment_count_sub.c.topic_id)
            .outerjoin(like_count_sub, Topic.id == like_count_sub.c.topic_id)
            .with_entities(
                Topic.id,
                Topic.title,
                Topic.description,
                Topic.domain,
                Topic.stance_anchor,
                Topic.created_at,
                func.coalesce(comment_count_sub.c.cnt, 0).label('comment_count'),
                func.coalesce(like_count_sub.c.cnt, 0).label('like_count'),
            )
        )

        # 排序
        if sort == 'latest':
            query = query.order_by(Topic.created_at.desc())
        elif sort == 'hot':
            query = query.order_by(func.coalesce(like_count_sub.c.cnt, 0).desc(), Topic.created_at.desc())
        else:  # recommend: 按点赞数+时间综合排序
            query = query.order_by(
                func.coalesce(like_count_sub.c.cnt, 0).desc(),
                Topic.created_at.desc()
            )

        topics = query.all()

        return [{
            'id': t.id,
            'title': t.title,
            'description': t.description,
            'domain': t.domain or 'daily_life',
            'stance_anchor': t.stance_anchor or 'neutral',
            'comment_count': t.comment_count,
            'like_count': t.like_count,
            'created_at': t.created_at.isoformat(),
        } for t in topics]

    @ns.expect(ns.model('TopicCreate', {
        'title': fields.String(required=True),
        'description': fields.String(default=''),
        'domain': fields.String(default='daily_life'),
        'stance_anchor': fields.String(default='neutral'),
    }))
    @jwt_required()
    def post(self):
        """创建话题"""
        user = get_current_user()
        if not user or user.role not in ('researcher', 'admin'):
            return {'error': '只有研究者或管理员可以创建实验议题'}, 403
        data = request.get_json()
        topic = Topic(
            title=data['title'],
            description=data.get('description', ''),
            domain=data.get('domain', 'daily_life'),
            stance_anchor=data.get('stance_anchor', 'neutral'),
        )
        db.session.add(topic)
        db.session.commit()
        return {
            'id': topic.id,
            'title': topic.title,
            'description': topic.description,
            'domain': topic.domain,
            'stance_anchor': topic.stance_anchor,
            'comment_count': 0,
            'like_count': 0,
        }, 201


@ns.route('/<int:id>')
class TopicDetail(Resource):
    def get(self, id):
        """获取单个话题详情"""
        topic = Topic.query.get_or_404(id)

        comment_count = StudyComment.query.filter_by(topic_id=id, is_active=True).count()
        like_count = db.session.query(func.coalesce(func.sum(StudyComment.fixed_like_count), 0)).filter(
            StudyComment.topic_id == id,
            StudyComment.is_active.is_(True),
        ).scalar()

        return {
            'id': topic.id,
            'title': topic.title,
            'description': topic.description,
            'domain': getattr(topic, 'domain', 'daily_life') or 'daily_life',
            'stance_anchor': getattr(topic, 'stance_anchor', 'neutral') or 'neutral',
            'comment_count': comment_count,
            'like_count': like_count,
            'created_at': topic.created_at.isoformat(),
        }
