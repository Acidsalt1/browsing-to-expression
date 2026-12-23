import csv
import io
import json
from datetime import datetime, timedelta

from flask import Response, request
from flask_jwt_extended import jwt_required
from flask_restx import Namespace, Resource
from sqlalchemy import func

from models import db
from models.study import (
    DistributionDragEvent,
    ParticipantAuthoredComment,
    ParticipantCommentOrder,
    StudyComment,
    StudyEventLog,
    StudyInteraction,
    StudyParticipant,
    StudyPageSubmission,
    StudyQuestionnaireResponse,
    iso_utc,
)
from models.topic import Topic
from models.agent import AgentDecisionLog, AgentRun
from models.comment import Comment
from models.exposure import Exposure
from models.participant_condition import ParticipantCondition
from models.position import Position
from models.questionnaire import QuestionnaireResponse
from models.reaction import Reaction
from models.user import User
from services.auth_helpers import get_current_user
from services.study_engine import AGGREGATIONS, INTERACTIONS, get_settings, update_settings


ns = Namespace('study-admin', description='3×3 实验后台管理')


def require_researcher():
    user = get_current_user()
    if not user or not user.is_active:
        ns.abort(403, '账号不可用')
    if user.role not in ('researcher', 'admin'):
        ns.abort(403, '需要 researcher 或 admin 权限')
    return user


def csv_response(filename, fieldnames, rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
    payload = '\ufeff' + stream.getvalue()
    return Response(
        payload.encode('utf-8'),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename="{filename}"'},
    )


def parse_fixed_timestamp(value):
    if not value:
        raise ValueError('fixed_timestamp 不能为空')
    return datetime.fromisoformat(str(value).replace('Z', '+00:00')).replace(tzinfo=None)


def json_value(value):
    if isinstance(value, datetime):
        return iso_utc(value)
    return value


def model_dict(row, model):
    return {column.name: json_value(getattr(row, column.name)) for column in model.__table__.columns}


@ns.route('/settings')
class StudyAdminSettings(Resource):
    @jwt_required()
    def get(self):
        require_researcher()
        return get_settings()

    @jwt_required()
    def put(self):
        require_researcher()
        try:
            settings = update_settings(request.get_json() or {})
            # 后台调整最长时间后，同步更新正在评论区中的参与者。
            # 已打开的参与者页面刷新后会立即显示新的截止时间。
            for participant in StudyParticipant.query.filter_by(experiment_status='discussion').all():
                if participant.discussion_started_at:
                    participant.discussion_ends_at = participant.discussion_started_at + timedelta(
                        seconds=settings['discussion_duration_seconds']
                    )
            db.session.commit()
            return settings
        except (TypeError, ValueError) as exc:
            db.session.rollback()
            return {'error': str(exc)}, 400


@ns.route('/topics')
class StudyAdminTopics(Resource):
    @jwt_required()
    def get(self):
        require_researcher()
        topics = Topic.query.order_by(Topic.created_at.desc()).all()
        return [{
            'id': topic.id,
            'title': topic.title,
            'description': topic.description,
            'material_count': StudyComment.query.filter_by(topic_id=topic.id, is_active=True).count(),
            'participant_count': StudyParticipant.query.filter_by(topic_id=topic.id).count(),
        } for topic in topics]

    @jwt_required()
    def post(self):
        require_researcher()
        data = request.get_json() or {}
        title = str(data.get('title') or '').strip()
        if not title:
            return {'error': 'title 不能为空'}, 400
        topic = Topic(
            title=title,
            description=str(data.get('description') or '').strip(),
            domain=str(data.get('domain') or 'public_issue'),
            stance_anchor='neutral',
        )
        db.session.add(topic)
        db.session.commit()
        return {'id': topic.id, 'title': topic.title, 'description': topic.description}, 201


@ns.route('/topics/<int:topic_id>')
class StudyAdminTopicDetail(Resource):
    @jwt_required()
    def put(self, topic_id):
        require_researcher()
        topic = Topic.query.get_or_404(topic_id)
        data = request.get_json() or {}
        if 'title' in data:
            title = str(data['title']).strip()
            if not title:
                return {'error': 'title 不能为空'}, 400
            topic.title = title
        if 'description' in data:
            topic.description = str(data['description']).strip()
        db.session.commit()
        return {'id': topic.id, 'title': topic.title, 'description': topic.description}

    @jwt_required()
    def delete(self, topic_id):
        require_researcher()
        topic = Topic.query.get_or_404(topic_id)
        try:
            participant_ids = [row.id for row in StudyParticipant.query.filter_by(topic_id=topic_id).all()]
            study_comment_ids = [row.id for row in StudyComment.query.filter_by(topic_id=topic_id).all()]
            legacy_comment_ids = [row.id for row in Comment.query.filter_by(topic_id=topic_id).all()]
            run_ids = [row.id for row in AgentRun.query.filter_by(topic_id=topic_id).all()]

            if participant_ids:
                ParticipantCommentOrder.query.filter(ParticipantCommentOrder.participant_fk.in_(participant_ids)).delete(synchronize_session=False)
                StudyEventLog.query.filter(StudyEventLog.participant_fk.in_(participant_ids)).delete(synchronize_session=False)
                StudyInteraction.query.filter(StudyInteraction.participant_fk.in_(participant_ids)).delete(synchronize_session=False)
                StudyQuestionnaireResponse.query.filter(StudyQuestionnaireResponse.participant_fk.in_(participant_ids)).delete(synchronize_session=False)
                ParticipantAuthoredComment.query.filter(ParticipantAuthoredComment.participant_fk.in_(participant_ids)).delete(synchronize_session=False)
                DistributionDragEvent.query.filter(DistributionDragEvent.participant_fk.in_(participant_ids)).delete(synchronize_session=False)
                StudyPageSubmission.query.filter(StudyPageSubmission.participant_fk.in_(participant_ids)).delete(synchronize_session=False)
            if study_comment_ids:
                StudyInteraction.query.filter(StudyInteraction.comment_id.in_(study_comment_ids)).delete(synchronize_session=False)
                ParticipantCommentOrder.query.filter(ParticipantCommentOrder.comment_id.in_(study_comment_ids)).delete(synchronize_session=False)
                StudyComment.query.filter(StudyComment.id.in_(study_comment_ids)).update(
                    {StudyComment.parent_id: None}, synchronize_session=False
                )
                StudyComment.query.filter(StudyComment.id.in_(study_comment_ids)).delete(synchronize_session=False)

            StudyParticipant.query.filter_by(topic_id=topic_id).delete(synchronize_session=False)
            ParticipantAuthoredComment.query.filter_by(topic_id=topic_id).delete(synchronize_session=False)
            if legacy_comment_ids:
                Reaction.query.filter(Reaction.comment_id.in_(legacy_comment_ids)).delete(synchronize_session=False)
                Comment.query.filter(Comment.id.in_(legacy_comment_ids)).update(
                    {Comment.parent_id: None}, synchronize_session=False
                )
                Comment.query.filter(Comment.id.in_(legacy_comment_ids)).delete(synchronize_session=False)
            if run_ids:
                AgentDecisionLog.query.filter(AgentDecisionLog.run_id.in_(run_ids)).delete(synchronize_session=False)
            AgentDecisionLog.query.filter_by(topic_id=topic_id).delete(synchronize_session=False)
            AgentRun.query.filter_by(topic_id=topic_id).delete(synchronize_session=False)
            Exposure.query.filter_by(topic_id=topic_id).delete(synchronize_session=False)
            ParticipantCondition.query.filter_by(topic_id=topic_id).delete(synchronize_session=False)
            Position.query.filter_by(topic_id=topic_id).delete(synchronize_session=False)
            QuestionnaireResponse.query.filter_by(topic_id=topic_id).delete(synchronize_session=False)

            summary = {
                'participant_count': len(participant_ids),
                'study_comment_count': len(study_comment_ids),
                'legacy_comment_count': len(legacy_comment_ids),
            }
            db.session.delete(topic)
            db.session.commit()
            return {'message': '话题及其关联数据已删除', 'deleted': summary}
        except Exception:
            db.session.rollback()
            return {'error': '删除失败，关联数据未发生改变'}, 500


@ns.route('/topics/<int:topic_id>/comments')
class StudyAdminComments(Resource):
    @jwt_required()
    def get(self, topic_id):
        require_researcher()
        Topic.query.get_or_404(topic_id)
        comments = StudyComment.query.filter_by(topic_id=topic_id).order_by(StudyComment.normal_rank, StudyComment.id).all()
        return [{
            'comment_id': comment.id,
            'source_comment_id': comment.source_comment_id,
            'parent_id': comment.parent_id,
            'stance': comment.stance,
            'argument_category': comment.argument_category,
            'civility_score': comment.civility_score,
            'deliberative_quality_score': comment.deliberative_quality_score,
            'text_length': comment.text_length,
            'fixed_like_count': comment.fixed_like_count,
            'fixed_timestamp': iso_utc(comment.fixed_timestamp),
            'normal_rank': comment.normal_rank,
            'author_name': comment.author_name,
            'content': comment.content,
            'material_set': comment.material_set,
            'is_test': comment.is_test,
            'is_active': comment.is_active,
        } for comment in comments]

    @jwt_required()
    def post(self, topic_id):
        require_researcher()
        Topic.query.get_or_404(topic_id)
        data = request.get_json() or {}
        items = data.get('comments')
        if not isinstance(items, list) or not items:
            return {'error': 'comments 必须是非空数组'}, 400
        replace_existing = bool(data.get('replace_existing', False))
        material_set = str(data.get('material_set') or 'default')
        is_test = bool(data.get('is_test', False))
        required = ('comment_id', 'stance', 'author_name', 'content', 'fixed_timestamp', 'fixed_like_count', 'normal_rank')
        try:
            if StudyComment.query.filter_by(topic_id=topic_id).count() and not replace_existing:
                raise ValueError('该议题已存在评论池；如需修订，请在无参与者时选择替换，正式实验建议新建议题版本')
            for item in items:
                missing = [key for key in required if key not in item]
                if missing:
                    raise ValueError(f'评论缺少字段：{", ".join(missing)}')
                if item['stance'] not in ('support', 'neutral', 'oppose'):
                    raise ValueError('stance 必须是 support、neutral 或 oppose')
                parse_fixed_timestamp(item['fixed_timestamp'])
            if replace_existing:
                if StudyParticipant.query.filter_by(topic_id=topic_id).count():
                    raise ValueError('已有参与者数据时不能替换评论池，请新建话题版本')
                StudyComment.query.filter_by(topic_id=topic_id).delete(synchronize_session=False)
                db.session.flush()

            source_map = {}
            pending_parents = []
            for item in sorted(items, key=lambda value: (value.get('parent_id') is not None, int(value['normal_rank']))):
                content = str(item['content'])
                comment = StudyComment(
                    topic_id=topic_id,
                    source_comment_id=str(item['comment_id']),
                    stance=item['stance'],
                    argument_category=str(item.get('argument_category') or ''),
                    civility_score=item.get('civility_score'),
                    deliberative_quality_score=item.get('deliberative_quality_score'),
                    text_length=int(item.get('text_length') or len(content)),
                    fixed_like_count=max(0, int(item['fixed_like_count'])),
                    fixed_timestamp=parse_fixed_timestamp(item['fixed_timestamp']),
                    normal_rank=int(item['normal_rank']),
                    author_name=str(item['author_name']).strip(),
                    content=content,
                    material_set=material_set,
                    is_test=is_test,
                    is_active=True,
                )
                db.session.add(comment)
                db.session.flush()
                source_map[str(item['comment_id'])] = comment
                pending_parents.append((comment, item.get('parent_id')))
            for comment, source_parent_id in pending_parents:
                if source_parent_id is not None:
                    parent = source_map.get(str(source_parent_id))
                    if not parent:
                        raise ValueError(f'找不到父评论：{source_parent_id}')
                    comment.parent_id = parent.id
            db.session.commit()
            return {'message': '评论池导入成功', 'count': len(items), 'is_test': is_test}, 201
        except (TypeError, ValueError) as exc:
            db.session.rollback()
            return {'error': str(exc)}, 400


@ns.route('/stats/<int:topic_id>')
class StudyAdminStats(Resource):
    @jwt_required()
    def get(self, topic_id):
        require_researcher()
        rows = (
            db.session.query(
                StudyParticipant.interaction_condition,
                StudyParticipant.aggregation_condition,
                func.count(StudyParticipant.id),
            )
            .filter(StudyParticipant.topic_id == topic_id, StudyParticipant.assignment_time.isnot(None))
            .group_by(StudyParticipant.interaction_condition, StudyParticipant.aggregation_condition)
            .all()
        )
        count_map = {(i, a): count for i, a, count in rows}
        active = set(get_settings()['active_conditions'])
        cells = []
        for interaction in INTERACTIONS:
            for aggregation in AGGREGATIONS:
                condition_id = f'{interaction}__{aggregation}'
                cells.append({
                    'condition_id': condition_id,
                    'interaction': interaction,
                    'aggregation': aggregation,
                    'count': count_map.get((interaction, aggregation), 0),
                    'is_active': condition_id in active,
                })
        return {'topic_id': topic_id, 'total': sum(item['count'] for item in cells), 'conditions': cells}


@ns.route('/participants/<string:participant_id>/trace')
class StudyAdminParticipantTrace(Resource):
    @jwt_required()
    def get(self, participant_id):
        require_researcher()
        participant = StudyParticipant.query.filter_by(participant_id=participant_id).first()
        if participant is None:
            anonymous_rows = (
                db.session.query(StudyParticipant, User)
                .join(User, User.id == StudyParticipant.user_id)
                .filter(User.username.like('p\\_%', escape='\\'))
                .all()
            )
            participant = next((row for row, user in anonymous_rows if user.display_name == participant_id), None)
        if participant is None:
            return {'error': '未找到该参与者编号或称号'}, 404
        participant_user = User.query.get(participant.user_id)
        responses = StudyQuestionnaireResponse.query.filter_by(participant_fk=participant.id).order_by(
            StudyQuestionnaireResponse.first_response_time
        ).all()
        events = StudyEventLog.query.filter_by(participant_fk=participant.id).order_by(StudyEventLog.event_timestamp).all()
        orders = ParticipantCommentOrder.query.filter_by(participant_fk=participant.id).order_by(
            ParticipantCommentOrder.displayed_rank
        ).all()
        comments = ParticipantAuthoredComment.query.filter_by(participant_fk=participant.id).all()
        return {
            'participant': {
                'participant_title': participant_user.display_name if participant_user else None,
                **model_dict(participant, StudyParticipant),
            },
            'responses': [model_dict(row, StudyQuestionnaireResponse) for row in responses],
            'events': [model_dict(row, StudyEventLog) for row in events],
            'comment_order': [model_dict(row, ParticipantCommentOrder) for row in orders],
            'participant_comments': [model_dict(row, ParticipantAuthoredComment) for row in comments],
        }


@ns.route('/export/<string:dataset>')
class StudyAdminExport(Resource):
    @jwt_required()
    def get(self, dataset):
        require_researcher()
        topic_id = request.args.get('topic_id', type=int)
        if dataset == 'participants':
            query = StudyParticipant.query
            if topic_id:
                query = query.filter_by(topic_id=topic_id)
            rows = []
            for row in query.order_by(StudyParticipant.created_at).all():
                data = {column.name: getattr(row, column.name) for column in StudyParticipant.__table__.columns}
                user = User.query.get(row.user_id)
                data['participant_title'] = user.display_name if user else ''
                rows.append(data)
            fields = ['participant_title'] + [column.name for column in StudyParticipant.__table__.columns]
        elif dataset == 'events':
            query = StudyEventLog.query.join(StudyParticipant, StudyParticipant.id == StudyEventLog.participant_fk)
            if topic_id:
                query = query.filter(StudyParticipant.topic_id == topic_id)
            rows = [{column.name: getattr(row, column.name) for column in StudyEventLog.__table__.columns} for row in query.order_by(StudyEventLog.event_timestamp).all()]
            fields = [column.name for column in StudyEventLog.__table__.columns]
        elif dataset == 'orders':
            query = db.session.query(ParticipantCommentOrder, StudyParticipant.participant_id).join(
                StudyParticipant, StudyParticipant.id == ParticipantCommentOrder.participant_fk
            )
            if topic_id:
                query = query.filter(StudyParticipant.topic_id == topic_id)
            rows = []
            for order, participant_id in query.order_by(StudyParticipant.id, ParticipantCommentOrder.displayed_rank).all():
                rows.append({'participant_id': participant_id, **{column.name: getattr(order, column.name) for column in ParticipantCommentOrder.__table__.columns}})
            fields = ['participant_id'] + [column.name for column in ParticipantCommentOrder.__table__.columns]
        elif dataset == 'responses':
            query = StudyQuestionnaireResponse.query.join(StudyParticipant, StudyParticipant.id == StudyQuestionnaireResponse.participant_fk)
            if topic_id:
                query = query.filter(StudyParticipant.topic_id == topic_id)
            rows = [{column.name: getattr(row, column.name) for column in StudyQuestionnaireResponse.__table__.columns} for row in query.order_by(StudyQuestionnaireResponse.id).all()]
            fields = [column.name for column in StudyQuestionnaireResponse.__table__.columns]
        elif dataset == 'participant-comments':
            query = ParticipantAuthoredComment.query
            if topic_id:
                query = query.filter_by(topic_id=topic_id)
            rows = [{column.name: getattr(row, column.name) for column in ParticipantAuthoredComment.__table__.columns} for row in query.order_by(ParticipantAuthoredComment.id).all()]
            fields = [column.name for column in ParticipantAuthoredComment.__table__.columns]
        elif dataset == 'interactions':
            query = StudyInteraction.query.join(StudyParticipant, StudyParticipant.id == StudyInteraction.participant_fk)
            if topic_id:
                query = query.filter(StudyParticipant.topic_id == topic_id)
            rows = [{column.name: getattr(row, column.name) for column in StudyInteraction.__table__.columns} for row in query.order_by(StudyInteraction.id).all()]
            fields = [column.name for column in StudyInteraction.__table__.columns]
        elif dataset == 'distribution-drags':
            query = DistributionDragEvent.query.join(StudyParticipant, StudyParticipant.id == DistributionDragEvent.participant_fk)
            if topic_id:
                query = query.filter(StudyParticipant.topic_id == topic_id)
            rows = [{column.name: getattr(row, column.name) for column in DistributionDragEvent.__table__.columns} for row in query.order_by(DistributionDragEvent.id).all()]
            fields = [column.name for column in DistributionDragEvent.__table__.columns]
        else:
            return {'error': '未知导出数据集'}, 404
        return csv_response(f'{dataset}.csv', fields, rows)
