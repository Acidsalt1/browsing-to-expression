import json
import uuid
from datetime import datetime, timedelta

from flask import request
from flask_jwt_extended import get_jwt_identity, jwt_required
from flask_restx import Namespace, Resource

from models import db
from models.study import (
    DistributionDragEvent,
    ParticipantAuthoredComment,
    ParticipantCommentOrder,
    StudyComment,
    StudyEventLog,
    StudyInteraction,
    StudyPageSubmission,
    StudyParticipant,
    StudyQuestionnaireResponse,
    iso_utc,
)
from models.topic import Topic
from services.study_engine import (
    assign_condition,
    attitude_direction,
    begin_discussion,
    capabilities,
    generate_fixed_order,
    get_settings,
    task_validation,
    utcnow,
)
from services.study_questionnaire import POSTTEST_PAGES, PRETEST_ITEMS, required_item_ids


ns = Namespace('study', description='3×3 在线讨论实验流程')


def current_user_id():
    return int(get_jwt_identity())


def participant_for(topic_id, required=True):
    participant = StudyParticipant.query.filter_by(user_id=current_user_id(), topic_id=topic_id).first()
    if required and not participant:
        ns.abort(404, '尚未进入该实验话题')
    return participant


def parse_timestamp(value):
    if not value:
        return utcnow()
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00')).replace(tzinfo=None)
    except (TypeError, ValueError):
        return utcnow()


def log_event(participant, event_type, page_name=None, target_id=None, payload=None, timestamp=None):
    event = StudyEventLog(
        participant_fk=participant.id,
        participant_id=participant.participant_id,
        session_id=participant.session_id,
        event_type=event_type,
        event_timestamp=parse_timestamp(timestamp),
        page_name=page_name,
        target_id=str(target_id) if target_id is not None else None,
        event_payload=json.dumps(payload or {}, ensure_ascii=False),
    )
    db.session.add(event)
    return event


def save_response(participant, phase, section_id, item_id, value, submitted=False):
    now = utcnow()
    response = StudyQuestionnaireResponse.query.filter_by(
        participant_fk=participant.id,
        phase=phase,
        item_id=item_id,
    ).first()
    encoded = json.dumps(value, ensure_ascii=False)
    if response:
        if response.response_value != encoded:
            response.change_count += 1
        response.response_value = encoded
        response.final_response_time = now
    else:
        response = StudyQuestionnaireResponse(
            participant_fk=participant.id,
            participant_id=participant.participant_id,
            phase=phase,
            section_id=section_id,
            item_id=item_id,
            response_value=encoded,
            first_response_time=now,
            final_response_time=now,
        )
        db.session.add(response)
    if submitted:
        response.submitted_at = now
    return response


def response_map(participant, phase):
    rows = StudyQuestionnaireResponse.query.filter_by(participant_fk=participant.id, phase=phase).all()
    values = {}
    for row in rows:
        try:
            values[row.item_id] = json.loads(row.response_value)
        except (TypeError, ValueError):
            values[row.item_id] = row.response_value
    return values


def discussion_progress(participant):
    settings = get_settings()
    duration_ms = max(1000, int(settings['discussion_duration_seconds']) * 1000)
    active_ms = max(0, min(duration_ms, int(participant.active_discussion_ms or 0)))
    remaining_ms = max(0, duration_ms - active_ms)
    return {
        'duration_seconds': duration_ms // 1000,
        'active_discussion_ms': active_ms,
        'remaining_seconds': (remaining_ms + 999) // 1000,
        'minimum_dwell_seconds': int(settings['minimum_dwell_seconds']),
        'minimum_dwell_met': active_ms >= int(settings['minimum_dwell_seconds']) * 1000,
    }


def ordered_comment_tree(participant):
    rows = (
        db.session.query(ParticipantCommentOrder, StudyComment)
        .join(StudyComment, StudyComment.id == ParticipantCommentOrder.comment_id)
        .filter(ParticipantCommentOrder.participant_fk == participant.id)
        .order_by(ParticipantCommentOrder.displayed_rank)
        .all()
    )
    nodes = {}
    ordered = []
    for order, comment in rows:
        node = {
            'id': comment.id,
            'parent_id': comment.parent_id,
            'author_name': comment.author_name,
            'content': comment.content,
            'fixed_timestamp': iso_utc(comment.fixed_timestamp),
            'fixed_like_count': comment.fixed_like_count,
            'displayed_rank': order.displayed_rank,
            'replies': [],
        }
        nodes[comment.id] = node
        ordered.append((comment, node))
    roots = []
    for comment, node in ordered:
        if comment.parent_id and comment.parent_id in nodes:
            nodes[comment.parent_id]['replies'].append(node)
        else:
            roots.append(node)
    return roots


def discussion_reaction_state(participant):
    rows = StudyInteraction.query.filter_by(participant_fk=participant.id).order_by(StudyInteraction.created_at).all()
    state = {}
    for row in rows:
        if row.interaction_status == 'active':
            state[str(row.comment_id)] = row.interaction_type
        elif state.get(str(row.comment_id)) == row.interaction_type:
            state.pop(str(row.comment_id), None)
    return state


@ns.route('/topic/<int:topic_id>/enter')
class StudyEnter(Resource):
    @jwt_required()
    def post(self, topic_id):
        Topic.query.get_or_404(topic_id, description='话题不存在')
        data = request.get_json(silent=True) or {}
        participant = participant_for(topic_id, required=False)
        if participant is None:
            participant = StudyParticipant(
                user_id=current_user_id(),
                topic_id=topic_id,
                session_id=data.get('session_id') or str(uuid.uuid4()),
                experiment_version=get_settings()['experiment_version'],
                consent=bool(data.get('consent', True)),
                eligibility=bool(data.get('eligibility', True)),
                is_test=bool(data.get('is_test', False)),
                device_type=data.get('device_type'),
                screen_size=data.get('screen_size'),
                browser=(data.get('browser') or request.user_agent.string)[:160],
            )
            db.session.add(participant)
            db.session.flush()
        else:
            participant.refreshed = True
        log_event(participant, 'topic_page_enter', 'topic')
        db.session.commit()
        return participant.public_dict()


@ns.route('/topic/<int:topic_id>/continue')
class StudyContinue(Resource):
    @jwt_required()
    def post(self, topic_id):
        participant = participant_for(topic_id)
        if participant.experiment_status not in ('topic', 'pretest'):
            return participant.public_dict()
        now = utcnow()
        participant.continue_button_click_time = participant.continue_button_click_time or now
        participant.topic_page_leave_time = participant.topic_page_leave_time or now
        if participant.topic_page_enter_time:
            participant.topic_page_duration_ms = max(0, int((participant.topic_page_leave_time - participant.topic_page_enter_time).total_seconds() * 1000))
        participant.experiment_status = 'pretest'
        log_event(participant, 'continue_button_click', 'topic')
        log_event(participant, 'topic_page_leave', 'topic', payload={'duration_ms': participant.topic_page_duration_ms})
        db.session.commit()
        return participant.public_dict()


@ns.route('/topic/<int:topic_id>/state')
class StudyState(Resource):
    @jwt_required()
    def get(self, topic_id):
        participant = participant_for(topic_id)
        data = participant.public_dict()
        data['pretest_answers'] = response_map(participant, 'pretest')
        data['posttest_answers'] = response_map(participant, 'posttest')
        data['posttest_page_count'] = len(POSTTEST_PAGES)
        return data


@ns.route('/topic/<int:topic_id>/answer')
class StudyAnswer(Resource):
    @jwt_required()
    def put(self, topic_id):
        participant = participant_for(topic_id)
        data = request.get_json() or {}
        phase = data.get('phase')
        if phase not in ('pretest', 'posttest'):
            return {'error': 'phase 必须是 pretest 或 posttest'}, 400
        if phase == 'pretest' and participant.experiment_status != 'pretest':
            return {'error': '前测已锁定，不能修改'}, 409
        if phase == 'posttest' and participant.experiment_status != 'posttest':
            return {'error': '当前不能填写后测'}, 409
        item_id = str(data.get('item_id') or '').strip()
        if not item_id or 'value' not in data:
            return {'error': 'item_id 和 value 不能为空'}, 400
        save_response(participant, phase, data.get('section_id') or phase, item_id, data['value'])
        log_event(participant, 'questionnaire_answer_saved', phase, item_id, {'phase': phase})
        db.session.commit()
        return {'message': '已保存'}


@ns.route('/topic/<int:topic_id>/pretest')
class StudyPretest(Resource):
    @jwt_required()
    def get(self, topic_id):
        participant = participant_for(topic_id)
        return {'items': PRETEST_ITEMS, 'answers': response_map(participant, 'pretest')}

    @jwt_required()
    def post(self, topic_id):
        participant = participant_for(topic_id)
        if participant.experiment_status != 'pretest':
            return {'error': '前测已提交或当前阶段不正确'}, 409
        data = request.get_json() or {}
        answers = data.get('answers') or {}
        missing = [item['id'] for item in PRETEST_ITEMS if item['id'] not in answers]
        if missing:
            return {'error': f'请完成全部前测题目：{", ".join(missing)}'}, 400
        try:
            for item in PRETEST_ITEMS:
                value = int(answers[item['id']])
                if value < 1 or value > 7:
                    raise ValueError
                save_response(participant, 'pretest', 'pretest', item['id'], value, submitted=True)
            # 正式问卷不包含额外的“强制倾向”题。中立回答按既有
            # neutral_unable_rule 处理，以保证分组和排序逻辑仍然可用。
            initial_attitude = int(answers['Q1'])
            forced = 'unable' if initial_attitude == 4 else None
            direction, _ = attitude_direction(initial_attitude, forced)
        except (TypeError, ValueError):
            return {'error': '前测量表答案必须为1—7'}, 400

        participant.initial_attitude = initial_attitude
        participant.forced_attitude_direction = forced if participant.initial_attitude == 4 else direction
        try:
            assign_condition(participant)
            generate_fixed_order(participant)
        except ValueError as exc:
            db.session.rollback()
            return {'error': str(exc)}, 400
        begin_discussion(participant)
        log_event(participant, 'pretest_submitted', 'pretest')
        db.session.commit()
        return participant.public_dict(), 201


@ns.route('/topic/<int:topic_id>/discussion')
class StudyDiscussion(Resource):
    @jwt_required()
    def get(self, topic_id):
        participant = participant_for(topic_id)
        if participant.experiment_status in ('topic', 'pretest'):
            return {'error': '请先完成前测'}, 403
        if participant.experiment_status in ('posttest', 'completed'):
            return {'redirect_status': participant.experiment_status}, 409
        prior_entries = StudyEventLog.query.filter_by(
            participant_fk=participant.id,
            event_type='discussion_page_enter',
        ).count()
        if prior_entries:
            participant.refreshed = True
        log_event(participant, 'discussion_page_enter', 'discussion', payload={'entry_number': prior_entries + 1})
        db.session.commit()
        settings = get_settings()
        progress = discussion_progress(participant)
        return {
            'participant_id': participant.participant_id,
            'discussion_started_at': iso_utc(participant.discussion_started_at),
            # 兼容旧客户端，同时以有效浏览时长为准，离开页面不会消耗时间。
            'discussion_ends_at': iso_utc(utcnow() + timedelta(seconds=progress['remaining_seconds'])),
            **progress,
            'capabilities': capabilities(participant),
            'requirements': {
                'minimum_dwell_seconds': settings['minimum_dwell_seconds'],
                'minimum_scroll_depth': settings['minimum_scroll_depth'],
                'minimum_exposure_count': settings['minimum_exposure_count'],
                'deep_comment_min_chars': settings['deep_comment_min_chars'],
            },
            'comments': ordered_comment_tree(participant),
            'reaction_state': discussion_reaction_state(participant),
            'max_scroll_depth': participant.max_scroll_depth,
            'exposed_comment_count': participant.exposed_comment_count,
        }


@ns.route('/topic/<int:topic_id>/discussion/heartbeat')
class StudyDiscussionHeartbeat(Resource):
    @jwt_required()
    def post(self, topic_id):
        participant = participant_for(topic_id)
        if participant.experiment_status != 'discussion':
            return {'error': '当前不在评论区阶段'}, 409
        data = request.get_json(silent=True) or {}
        # 心跳只接受一个短时间片，防止后台标签页或异常请求一次性推进流程。
        delta_ms = max(0, min(10000, int(data.get('active_delta_ms', 0))))
        if delta_ms:
            participant.active_discussion_ms = (participant.active_discussion_ms or 0) + delta_ms
            progress = discussion_progress(participant)
            participant.active_discussion_ms = progress['active_discussion_ms']
            log_event(participant, 'discussion_active_heartbeat', 'discussion', payload={'active_delta_ms': delta_ms})
            db.session.commit()
        return discussion_progress(participant)


@ns.route('/topic/<int:topic_id>/events')
class StudyEvents(Resource):
    @jwt_required()
    def post(self, topic_id):
        participant = participant_for(topic_id)
        data = request.get_json() or {}
        events = data.get('events') if isinstance(data.get('events'), list) else [data]
        accepted = 0
        for item in events[:200]:
            event_type = str(item.get('event_type') or '').strip()
            if not event_type:
                continue
            payload = item.get('event_payload') or {}
            log_event(
                participant,
                event_type,
                item.get('page_name'),
                item.get('target_id'),
                payload,
                item.get('event_timestamp'),
            )
            if event_type == 'scroll':
                participant.max_scroll_depth = max(participant.max_scroll_depth or 0, float(payload.get('depth', 0)))
            elif event_type == 'page_blur':
                participant.blur_count = (participant.blur_count or 0) + 1
            elif event_type == 'blur_duration':
                participant.blur_duration_ms = (participant.blur_duration_ms or 0) + max(0, int(payload.get('duration_ms', 0)))
            elif event_type == 'page_refresh':
                participant.refreshed = True
            accepted += 1
        db.session.commit()
        return {'accepted': accepted}, 201


@ns.route('/topic/<int:topic_id>/exposure/<int:comment_id>')
class StudyExposure(Resource):
    @jwt_required()
    def put(self, topic_id, comment_id):
        participant = participant_for(topic_id)
        order = ParticipantCommentOrder.query.filter_by(
            participant_fk=participant.id,
            comment_id=comment_id,
        ).first_or_404(description='该评论不在当前参与者的固定评论池中')
        data = request.get_json() or {}
        duration = max(0, int(data.get('visible_duration_ms', 0)))
        if not order.exposure_status:
            order.exposure_status = True
            order.first_visible_time = parse_timestamp(data.get('first_visible_time'))
        order.total_visible_duration_ms = max(order.total_visible_duration_ms or 0, duration)
        participant.exposed_comment_count = ParticipantCommentOrder.query.filter_by(
            participant_fk=participant.id,
            exposure_status=True,
        ).count()
        log_event(participant, 'comment_exposure', 'discussion', comment_id, {'visible_duration_ms': duration})
        db.session.commit()
        return {'message': '已记录'}


@ns.route('/topic/<int:topic_id>/interaction')
class StudyInteractionResource(Resource):
    @jwt_required()
    def post(self, topic_id):
        participant = participant_for(topic_id)
        if participant.experiment_status != 'discussion':
            return {'error': '当前不在评论区阶段'}, 409
        if participant.interaction_condition != 'light':
            return {'error': '当前互动条件不允许点赞或点踩'}, 403
        data = request.get_json() or {}
        comment_id = data.get('comment_id')
        interaction_type = data.get('interaction_type')
        if interaction_type not in ('like', 'dislike'):
            return {'error': 'interaction_type 必须是 like 或 dislike'}, 400
        if not ParticipantCommentOrder.query.filter_by(participant_fk=participant.id, comment_id=comment_id).first():
            return {'error': '评论不属于当前固定评论池'}, 404

        active = StudyInteraction.query.filter_by(
            participant_fk=participant.id,
            comment_id=comment_id,
            interaction_status='active',
        ).order_by(StudyInteraction.created_at.desc()).first()
        action = 'created'
        if active:
            active.interaction_status = 'cancelled'
            log_event(participant, 'reaction_cancelled', 'discussion', comment_id, {'type': active.interaction_type})
            if active.interaction_type == interaction_type:
                action = 'cancelled'
            else:
                action = 'switched'
        if action != 'cancelled':
            db.session.add(StudyInteraction(
                participant_fk=participant.id,
                comment_id=comment_id,
                interaction_type=interaction_type,
                interaction_status='active',
            ))
            log_event(participant, 'reaction_added', 'discussion', comment_id, {'type': interaction_type, 'action': action})
        db.session.commit()
        return {'action': action, 'reaction_state': discussion_reaction_state(participant)}


@ns.route('/topic/<int:topic_id>/participant-comment')
class StudyParticipantCommentResource(Resource):
    @jwt_required()
    def post(self, topic_id):
        participant = participant_for(topic_id)
        if participant.experiment_status != 'discussion':
            return {'error': '当前不在评论区阶段'}, 409
        if participant.interaction_condition != 'deep':
            return {'error': '当前互动条件不允许发表评论'}, 403
        content = str((request.get_json() or {}).get('content') or '').strip()
        minimum = get_settings()['deep_comment_min_chars']
        if len(content) < minimum:
            return {'error': f'评论至少需要{minimum}个字'}, 400
        duplicate = ParticipantAuthoredComment.query.filter_by(
            participant_fk=participant.id,
            content=content,
        ).first() is not None
        comment = ParticipantAuthoredComment(
            participant_fk=participant.id,
            participant_id=participant.participant_id,
            topic_id=topic_id,
            content=content,
            character_count=len(content),
            duplicate_submission=duplicate,
        )
        db.session.add(comment)
        log_event(participant, 'participant_comment_submitted', 'discussion', payload={
            'character_count': len(content),
            'duplicate_submission': duplicate,
        })
        db.session.commit()
        return {'message': '评论已提交', 'character_count': len(content)}, 201


@ns.route('/topic/<int:topic_id>/discussion/complete')
class StudyDiscussionComplete(Resource):
    @jwt_required()
    def post(self, topic_id):
        participant = participant_for(topic_id)
        if participant.experiment_status == 'posttest':
            return participant.public_dict()
        if participant.experiment_status != 'discussion':
            return {'error': '当前阶段不能进入后测'}, 409
        now = utcnow()
        progress = discussion_progress(participant)
        time_limit_reached = progress['remaining_seconds'] <= 0
        reaction_count = StudyInteraction.query.filter_by(
            participant_fk=participant.id,
            interaction_status='active',
        ).count()
        authored_count = ParticipantAuthoredComment.query.filter_by(participant_fk=participant.id).count()
        passed, messages = task_validation(participant, reaction_count, authored_count)
        # 最长时限到达后不再把未完成要求当成流程阻塞，只记录质量标记；
        # 时限内则允许满足最低要求的参与者提前进入后测。
        if not passed and not time_limit_reached:
            participant.task_requirements_met = False
            db.session.commit()
            return {'error': messages[0], 'requirements': messages}, 409
        participant.task_requirements_met = passed
        if not passed:
            participant.low_quality_flag = True
        participant.experiment_status = 'posttest'
        participant.posttest_started_at = now
        participant.current_posttest_page = 1
        log_event(participant, 'discussion_completed', 'discussion', payload={
            'time_limit_reached': time_limit_reached,
            'task_requirements_met': passed,
            'unmet_requirements': messages,
        })
        log_event(participant, 'discussion_page_leave', 'discussion')
        db.session.commit()
        return participant.public_dict()


@ns.route('/topic/<int:topic_id>/posttest')
class StudyPosttest(Resource):
    @jwt_required()
    def get(self, topic_id):
        participant = participant_for(topic_id)
        if participant.experiment_status not in ('posttest', 'completed'):
            return {'error': '请先完成评论区阶段'}, 403
        return {
            'pages': POSTTEST_PAGES,
            'current_page': participant.current_posttest_page,
            'answers': response_map(participant, 'posttest'),
            'completed': participant.experiment_status == 'completed',
        }


@ns.route('/topic/<int:topic_id>/distribution-event')
class StudyDistributionEvent(Resource):
    @jwt_required()
    def post(self, topic_id):
        participant = participant_for(topic_id)
        if participant.experiment_status != 'posttest' or participant.current_posttest_page != 1:
            return {'error': '当前不能操作观点分布题'}, 409
        data = request.get_json() or {}
        try:
            support = int(data['support_percentage'])
            neutral = int(data['neutral_percentage'])
            oppose = int(data['oppose_percentage'])
        except (KeyError, TypeError, ValueError):
            return {'error': '比例必须是整数'}, 400
        if min(support, neutral, oppose) < 0 or max(support, neutral, oppose) > 100 or support + neutral + oppose != 100:
            return {'error': '三个比例必须在0—100之间且合计为100%'}, 400
        sequence = DistributionDragEvent.query.filter_by(participant_fk=participant.id).count() + 1
        event = DistributionDragEvent(
            participant_fk=participant.id,
            participant_id=participant.participant_id,
            drag_sequence=sequence,
            support_percentage=support,
            neutral_percentage=neutral,
            oppose_percentage=oppose,
            event_timestamp=utcnow(),
        )
        db.session.add(event)
        save_response(participant, 'posttest', 'distribution', 'perceived_support_percentage', support)
        save_response(participant, 'posttest', 'distribution', 'perceived_neutral_percentage', neutral)
        save_response(participant, 'posttest', 'distribution', 'perceived_oppose_percentage', oppose)
        save_response(participant, 'posttest', 'distribution', 'distribution_adjustment_count', sequence)
        if sequence == 1:
            save_response(participant, 'posttest', 'distribution', 'distribution_first_interaction_time', iso_utc(event.event_timestamp))
            save_response(participant, 'posttest', 'distribution', 'distribution_initial_value', {'support': 34, 'neutral': 33, 'oppose': 33})
        save_response(participant, 'posttest', 'distribution', 'distribution_final_value', {'support': support, 'neutral': neutral, 'oppose': oppose})
        log_event(participant, 'distribution_adjusted', 'posttest_distribution', payload={
            'sequence': sequence, 'support': support, 'neutral': neutral, 'oppose': oppose,
        })
        db.session.commit()
        return {'sequence': sequence}, 201


@ns.route('/topic/<int:topic_id>/posttest/page/<int:page_number>')
class StudyPosttestPage(Resource):
    @jwt_required()
    def post(self, topic_id, page_number):
        participant = participant_for(topic_id)
        if participant.experiment_status != 'posttest':
            return {'error': '当前不能提交后测'}, 409
        if page_number != participant.current_posttest_page or page_number < 1 or page_number > len(POSTTEST_PAGES):
            return {'error': '后测页面顺序不正确'}, 409
        page = POSTTEST_PAGES[page_number - 1]
        data = request.get_json() or {}
        answers = data.get('answers') or {}
        existing = response_map(participant, 'posttest')
        combined = {**existing, **answers}

        if page['id'] == 'distribution':
            drag_count = DistributionDragEvent.query.filter_by(participant_fk=participant.id).count()
            required_distribution = ('perceived_support_percentage', 'perceived_neutral_percentage', 'perceived_oppose_percentage')
            if drag_count < 1 or any(item not in combined for item in required_distribution):
                return {'error': '请至少主动调整一次比例分布'}, 400
            if sum(int(combined[item]) for item in required_distribution) != 100:
                return {'error': '三个比例必须合计为100%'}, 400
            save_response(participant, 'posttest', page['id'], 'distribution_final_submit_time', iso_utc(utcnow()), submitted=True)
            for item in required_distribution:
                save_response(participant, 'posttest', page['id'], item, combined[item], submitted=True)
        else:
            missing = [item for item in required_item_ids(page) if item not in combined or combined[item] in (None, '')]
            if missing:
                return {'error': f'请完成本页全部必答题：{", ".join(missing)}'}, 400
            item_schema = {item['id']: item for item in page['items']}
            for item_id, schema in item_schema.items():
                if item_id not in combined:
                    continue
                value = combined[item_id]
                if schema['type'] == 'scale' and (not isinstance(value, int) or value < 1 or value > 7):
                    return {'error': f'{item_id} 必须选择1—7'}, 400
                save_response(participant, 'posttest', page['id'], item_id, value, submitted=True)

        db.session.add(StudyPageSubmission(
            participant_fk=participant.id,
            phase='posttest',
            page_id=page['id'],
            entered_at=parse_timestamp(data.get('entered_at')),
            duration_ms=max(0, int(data.get('duration_ms', 0))),
        ))
        log_event(participant, 'posttest_page_submitted', f'posttest_{page_number}', payload={'page_id': page['id']})
        if page_number == len(POSTTEST_PAGES):
            participant.experiment_status = 'completed'
            participant.completed_at = utcnow()
            checks = response_map(participant, 'posttest')
            pass_count = sum([
                checks.get('attention_check_1') == 2,
                checks.get('attention_check_2') == 6,
            ])
            save_response(participant, 'posttest', 'quality', 'attention_check_pass_count', pass_count, submitted=True)
            save_response(participant, 'posttest', 'quality', 'all_attention_checks_passed', pass_count == 2, submitted=True)
        else:
            participant.current_posttest_page += 1
        db.session.commit()
        return participant.public_dict()
