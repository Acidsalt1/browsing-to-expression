import json
import os
import random
from datetime import datetime

import requests
from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required
from models import db
from models.agent import AgentDecisionLog, AgentProfile, AgentRun
from models.comment import Comment
from models.position import Position
from models.reaction import Reaction
from models.topic import Topic
from models.user import User
from services.auth_helpers import get_current_user
from services.condition_assignment import get_or_assign_condition
from services.content_filter import filter_comments
from services.experiment_config import EXPERIMENT_CONDITIONS
from services.quantity_control import apply_quantity_limit

ns = Namespace('agent', description='Agent 接入与编排')

VALID_STANCES = ('support', 'oppose', 'neutral')
VALID_REACTIONS = ('like', 'dislike')
DEFAULT_AGENT_PASSWORD = 'agent1234'

profile_model = ns.model('AgentProfileCreate', {
    'external_agent_id': fields.String(required=True, description='Agent 系统侧 ID，例如 a1'),
    'nickname': fields.String(required=True, description='Agent 昵称'),
    'mbti': fields.String(default='INTP'),
    'knowledge_breadth': fields.String(default='medium'),
    'emotion_style': fields.String(default='mild'),
    'activity_level': fields.String(default='normal'),
    'expertise_domain': fields.String(default='daily_life'),
    'openness': fields.String(default='moderate'),
    'stance_prior': fields.Raw(default={}),
})

PRESET_AGENTS = [
    {'id': 'a1', 'nickname': '夜雨听风', 'mbti': 'ENTJ', 'knowledge_breadth': 'narrow', 'emotion_style': 'rational', 'activity_level': 'normal', 'expertise_domain': 'tech', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a2', 'nickname': '话痨君', 'mbti': 'ESTJ', 'knowledge_breadth': 'narrow', 'emotion_style': 'rational', 'activity_level': 'lurker', 'expertise_domain': 'humanities', 'openness': 'stubborn', 'stance_prior': {}},
    {'id': 'a3', 'nickname': '夜雨听风3', 'mbti': 'INTJ', 'knowledge_breadth': 'medium', 'emotion_style': 'rational', 'activity_level': 'vocal', 'expertise_domain': 'emotional', 'openness': 'stubborn', 'stance_prior': {}},
    {'id': 'a4', 'nickname': '段子手', 'mbti': 'ESTP', 'knowledge_breadth': 'narrow', 'emotion_style': 'rational', 'activity_level': 'normal', 'expertise_domain': 'science', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a5', 'nickname': '理想主义者', 'mbti': 'ENFJ', 'knowledge_breadth': 'broad', 'emotion_style': 'mild', 'activity_level': 'normal', 'expertise_domain': 'humanities', 'openness': 'open_minded', 'stance_prior': {}},
    {'id': 'a6', 'nickname': '深度思考者', 'mbti': 'INFP', 'knowledge_breadth': 'medium', 'emotion_style': 'heated', 'activity_level': 'normal', 'expertise_domain': 'economics', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a7', 'nickname': '冷眼旁观', 'mbti': 'ENTP', 'knowledge_breadth': 'broad', 'emotion_style': 'rational', 'activity_level': 'normal', 'expertise_domain': 'emotional', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a8', 'nickname': '段子手8', 'mbti': 'ISTJ', 'knowledge_breadth': 'narrow', 'emotion_style': 'heated', 'activity_level': 'lurker', 'expertise_domain': 'humanities', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a9', 'nickname': '理中客', 'mbti': 'ENFP', 'knowledge_breadth': 'medium', 'emotion_style': 'heated', 'activity_level': 'normal', 'expertise_domain': 'tech', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a10', 'nickname': '随缘姐', 'mbti': 'ESFJ', 'knowledge_breadth': 'medium', 'emotion_style': 'mild', 'activity_level': 'normal', 'expertise_domain': 'emotional', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a11', 'nickname': '调侃大师', 'mbti': 'ESFP', 'knowledge_breadth': 'medium', 'emotion_style': 'provocative', 'activity_level': 'vocal', 'expertise_domain': 'economics', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a12', 'nickname': '随缘姐12', 'mbti': 'INTP', 'knowledge_breadth': 'broad', 'emotion_style': 'mild', 'activity_level': 'normal', 'expertise_domain': 'humanities', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a13', 'nickname': '随缘姐13', 'mbti': 'ISTP', 'knowledge_breadth': 'narrow', 'emotion_style': 'rational', 'activity_level': 'lurker', 'expertise_domain': 'tech', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a14', 'nickname': '佛系青年', 'mbti': 'ISFP', 'knowledge_breadth': 'medium', 'emotion_style': 'heated', 'activity_level': 'normal', 'expertise_domain': 'humanities', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a15', 'nickname': '话痨君15', 'mbti': 'ISFJ', 'knowledge_breadth': 'narrow', 'emotion_style': 'heated', 'activity_level': 'normal', 'expertise_domain': 'science', 'openness': 'moderate', 'stance_prior': {}},
    {'id': 'a16', 'nickname': '数据控', 'mbti': 'INFJ', 'knowledge_breadth': 'medium', 'emotion_style': 'heated', 'activity_level': 'normal', 'expertise_domain': 'tech', 'openness': 'stubborn', 'stance_prior': {}},
]

run_model = ns.model('AgentRunCreate', {
    'topic_id': fields.Integer(required=True),
    'experiment_id': fields.String(description='不填则自动生成'),
    'rounds_total': fields.Integer(default=0),
    'params': fields.Raw(default={}),
})

turn_model = ns.model('AgentTurn', {
    'agent_profile_id': fields.Integer(required=True),
    'topic_id': fields.Integer(description='默认使用 run.topic_id'),
    'round_index': fields.Integer(default=0),
    'condition_id': fields.String(description='Agent 实验条件：auto/A/A1/A2/B/B1/B2/C/D'),
    'params': fields.Raw(default={}),
})

round_model = ns.model('AgentRound', {
    'topic_id': fields.Integer(description='默认使用 run.topic_id'),
    'round_index': fields.Integer(default=0),
    'agent_profile_ids': fields.List(fields.Integer, required=True),
    'condition_id': fields.String(description='Agent 实验条件：auto/A/A1/A2/B/B1/B2/C/D'),
    'shuffle': fields.Boolean(default=False),
    'params': fields.Raw(default={}),
})


def _require_researcher():
    user = get_current_user()
    if not user:
        return None, ({'error': '用户不存在'}, 404)
    if not user.is_active:
        return None, ({'error': '账号已被禁用'}, 403)
    if user.role not in ('researcher', 'admin'):
        return None, ({'error': '需要 researcher 或 admin 权限'}, 403)
    return user, None


def _json_loads(value, default):
    try:
        return json.loads(value or '')
    except (TypeError, ValueError):
        return default


def _profile_payload(profile):
    stance_prior = _json_loads(profile.stance_prior, {})
    return {
        'id': profile.external_agent_id,
        'nickname': profile.nickname,
        'mbti': profile.mbti,
        'knowledge_breadth': profile.knowledge_breadth,
        'emotion_style': profile.emotion_style,
        'activity_level': profile.activity_level,
        'expertise_domain': profile.expertise_domain,
        'openness': profile.openness,
        'stance_prior': stance_prior,
    }


def _create_profile_from_payload(data, password=None):
    external_agent_id = (data.get('external_agent_id') or data.get('id') or '').strip()
    nickname = (data.get('nickname') or '').strip()
    if not external_agent_id or not nickname:
        raise ValueError('external_agent_id 和 nickname 不能为空')
    if AgentProfile.query.filter_by(external_agent_id=external_agent_id).first():
        return None

    username = f'agent_{external_agent_id}'
    if User.query.filter_by(username=username).first():
        username = f'{username}_{int(datetime.utcnow().timestamp())}'
    platform_user = User(username=username, role='agent')
    platform_user.set_password(password or os.urandom(12).hex())
    db.session.add(platform_user)
    db.session.flush()

    profile = AgentProfile(
        user_id=platform_user.id,
        external_agent_id=external_agent_id,
        nickname=nickname,
        mbti=data.get('mbti') or 'INTP',
        knowledge_breadth=data.get('knowledge_breadth') or 'medium',
        emotion_style=data.get('emotion_style') or 'mild',
        activity_level=data.get('activity_level') or 'normal',
        expertise_domain=data.get('expertise_domain') or 'daily_life',
        openness=data.get('openness') or 'moderate',
        stance_prior=json.dumps(data.get('stance_prior') or {}, ensure_ascii=False),
    )
    db.session.add(profile)
    return profile


def _topic_payload(topic):
    return {
        'id': str(topic.id),
        'title': topic.title,
        'body': topic.description or '',
        'domain': topic.domain or 'daily_life',
        'stance_anchor': topic.stance_anchor or 'neutral',
    }


def _comment_depth(comment):
    depth = 1
    parent = comment.parent
    while parent:
        depth += 1
        parent = parent.parent
    return depth


def _comment_stance(comment):
    if comment.stance in VALID_STANCES:
        return comment.stance
    position = Position.query.filter_by(
        topic_id=comment.topic_id,
        user_id=comment.user_id,
    ).first()
    return position.stance if position else 'neutral'


def _comment_payload(comment):
    like_count = len([r for r in comment.reactions if r.type == 'like'])
    dislike_count = len([r for r in comment.reactions if r.type == 'dislike'])
    return {
        'id': str(comment.id),
        'topic_id': str(comment.topic_id),
        'author_id': str(comment.user_id),
        'parent_id': str(comment.parent_id) if comment.parent_id else None,
        'content': comment.content,
        'stance': _comment_stance(comment),
        'likes': like_count,
        'dislikes': dislike_count,
        'depth': _comment_depth(comment),
    }


def _resolve_condition_id(profile, topic_id, requested_condition_id=None):
    if requested_condition_id and requested_condition_id != 'auto':
        if requested_condition_id not in EXPERIMENT_CONDITIONS:
            raise ValueError(f'未知实验条件: {requested_condition_id}')
        return requested_condition_id
    return get_or_assign_condition(profile.user_id, topic_id)


def _agent_position(profile, topic_id):
    position = Position.query.filter_by(topic_id=topic_id, user_id=profile.user_id).first()
    if position:
        return position.stance

    stance_prior = _json_loads(profile.stance_prior, {})
    domain_prior = stance_prior.get(profile.expertise_domain)
    if isinstance(domain_prior, (int, float)):
        if domain_prior >= 0.67:
            stance = 'support'
        elif domain_prior <= 0.33:
            stance = 'oppose'
        else:
            stance = 'neutral'
    else:
        stance = 'neutral'
    db.session.add(Position(topic_id=topic_id, user_id=profile.user_id, stance=stance))
    db.session.flush()
    return stance


def _visible_comments(topic_id, profile=None, condition_id=None):
    comments = Comment.query.filter_by(topic_id=topic_id).order_by(Comment.created_at).all()
    if not profile or not condition_id:
        return {
            'condition_id': None,
            'condition_name': None,
            'can_interact': True,
            'comments': [_comment_payload(c) for c in comments],
            'total_available': len(comments),
            'shown_count': len(comments),
            'stance_summary': None,
        }

    condition = EXPERIMENT_CONDITIONS[condition_id]
    user_stance = _agent_position(profile, topic_id)
    filtered = filter_comments(user_stance, comments, condition, topic_id)
    limited = apply_quantity_limit(filtered['comments'], condition)
    return {
        'condition_id': condition_id,
        'condition_name': condition['name'],
        'position': condition['position'],
        'can_interact': condition['can_interact'],
        'comments': [_comment_payload(c) for c in limited['comments']],
        'total_available': limited['total_available'],
        'shown_count': limited['shown_count'],
        'stance_summary': filtered.get('stance_summary'),
    }


def _my_comment_ids(topic_id, profile):
    rows = Comment.query.filter_by(topic_id=topic_id, user_id=profile.user_id).all()
    return [str(c.id) for c in rows]


def _build_decide_payload(run, profile, topic, params, requested_condition_id=None):
    merged_params = _json_loads(run.params, {})
    merged_params.update(params or {})
    condition_id = _resolve_condition_id(profile, topic.id, requested_condition_id or merged_params.get('condition_id'))
    feed = _visible_comments(topic.id, profile, condition_id)
    return {
        'experiment_id': run.experiment_id,
        'agent': _profile_payload(profile),
        'topic': _topic_payload(topic),
        'visible_comments': feed['comments'],
        'my_comment_ids': _my_comment_ids(topic.id, profile),
        'condition': {
            'id': feed['condition_id'],
            'name': feed['condition_name'],
            'position': feed.get('position'),
            'can_interact': feed['can_interact'],
            'total_available': feed['total_available'],
            'shown_count': feed['shown_count'],
            'stance_summary': feed.get('stance_summary'),
        },
        'params': merged_params,
    }


def _call_agent_service(payload):
    base_url = os.environ.get('AGENT_SERVICE_URL', 'http://localhost:8010').rstrip('/')
    timeout = int(os.environ.get('AGENT_SERVICE_TIMEOUT', '120'))
    response = requests.post(f'{base_url}/agent/decide', json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


def _as_int(value):
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _upsert_position(topic_id, user_id, stance):
    if stance not in VALID_STANCES:
        return
    position = Position.query.filter_by(topic_id=topic_id, user_id=user_id).first()
    if position:
        position.stance = stance
    else:
        db.session.add(Position(topic_id=topic_id, user_id=user_id, stance=stance))


def _apply_decision(topic, profile, decision, can_interact=True):
    action = decision.get('action_type')
    target_id = _as_int(decision.get('target_id'))
    stance = decision.get('stance') if decision.get('stance') in VALID_STANCES else None
    applied = {
        'status': 'skipped',
        'created_comment_id': None,
        'created_reaction_id': None,
    }

    if not can_interact and action != 'observe':
        applied['status'] = 'blocked'
        applied['error'] = '该 Agent 当前实验条件为只读，动作已按实验规则拦截'
        return applied

    if action in ('post_comment', 'reply'):
        content = (decision.get('content') or '').strip()
        if not content:
            applied['error'] = 'Agent 返回空评论'
            return applied
        if action == 'reply':
            parent = Comment.query.filter_by(id=target_id, topic_id=topic.id).first()
            if not parent:
                applied['error'] = '目标评论不存在'
                return applied
        else:
            target_id = None

        comment = Comment(
            topic_id=topic.id,
            user_id=profile.user_id,
            parent_id=target_id,
            content=content,
            stance=stance or decision.get('current_stance') or 'neutral',
            is_agent=True,
            agent_profile_id=profile.id,
        )
        db.session.add(comment)
        db.session.flush()
        _upsert_position(topic.id, profile.user_id, comment.stance)
        applied.update(status='applied', created_comment_id=comment.id)
        return applied

    if action in VALID_REACTIONS:
        target = Comment.query.filter_by(id=target_id, topic_id=topic.id).first()
        if not target:
            applied['error'] = '目标评论不存在'
            return applied
        existing = Reaction.query.filter_by(comment_id=target.id, user_id=profile.user_id).first()
        if existing:
            existing.type = action
            applied.update(status='applied', created_reaction_id=existing.id)
            return applied
        reaction = Reaction(comment_id=target.id, user_id=profile.user_id, type=action)
        db.session.add(reaction)
        db.session.flush()
        applied.update(status='applied', created_reaction_id=reaction.id)
        return applied

    if action == 'observe':
        applied['status'] = 'observed'
        return applied

    applied['error'] = f'未知动作: {action}'
    return applied


def _log_decision(run, profile, topic, round_index, payload, decision, applied, error=None):
    log = AgentDecisionLog(
        run_id=run.id,
        experiment_id=run.experiment_id,
        topic_id=topic.id,
        agent_profile_id=profile.id,
        round_index=round_index,
        request_payload=json.dumps(payload, ensure_ascii=False),
        response_payload=json.dumps(decision or {}, ensure_ascii=False),
        action_type=(decision or {}).get('action_type'),
        target_comment_id=_as_int((decision or {}).get('target_id')),
        created_comment_id=applied.get('created_comment_id') if applied else None,
        created_reaction_id=applied.get('created_reaction_id') if applied else None,
        status='failed' if error else (applied or {}).get('status', 'skipped'),
        error=error or (applied or {}).get('error'),
    )
    db.session.add(log)
    return log


def _execute_turn(run, profile_id, topic_id, round_index, params, condition_id=None):
    profile = AgentProfile.query.get_or_404(profile_id, description='Agent profile 不存在')
    if not profile.is_active:
        return {'error': 'Agent profile 已停用'}, 400
    topic = Topic.query.get_or_404(topic_id, description='话题不存在')

    payload = _build_decide_payload(run, profile, topic, params, condition_id)
    decision = None
    applied = None
    try:
        if payload.get('condition', {}).get('can_interact') is False:
            decision = {
                'action_type': 'observe',
                'target_id': None,
                'stance': None,
                'content': None,
                'thought': '当前实验条件为只读，平台按实验规则不触发发言。',
                'current_stance': _agent_position(profile, topic.id),
                'stance_strength': None,
            }
        else:
            decision = _call_agent_service(payload)
        applied = _apply_decision(topic, profile, decision, payload.get('condition', {}).get('can_interact', True))
        log = _log_decision(run, profile, topic, round_index, payload, decision, applied)
        run.status = 'running'
        run.current_round = max(run.current_round or 0, round_index)
        db.session.commit()
        return {
            'decision': decision,
            'applied': applied,
            'log': log.to_dict(),
        }
    except Exception as exc:
        db.session.rollback()
        error = str(exc)
        log = _log_decision(run, profile, topic, round_index, payload, decision, applied, error=error)
        run.status = 'failed'
        db.session.add(log)
        db.session.commit()
        return {'error': error, 'decision': decision, 'applied': applied}, 502


@ns.route('/profiles')
class AgentProfileList(Resource):
    @jwt_required()
    def get(self):
        """获取 Agent 人格列表"""
        user, err = _require_researcher()
        if err:
            return err
        profiles = AgentProfile.query.order_by(AgentProfile.created_at.desc()).all()
        return {'profiles': [p.to_dict() for p in profiles]}

    @jwt_required()
    @ns.expect(profile_model)
    def post(self):
        """创建 Agent 人格，并自动创建 role=agent 的平台用户"""
        user, err = _require_researcher()
        if err:
            return err

        data = request.get_json() or {}
        try:
            profile = _create_profile_from_payload(data)
        except ValueError as exc:
            return {'error': str(exc)}, 400
        if profile is None:
            return {'error': 'external_agent_id 已存在'}, 409
        db.session.commit()
        return {'message': 'Agent profile 创建成功', 'profile': profile.to_dict()}, 201


@ns.route('/profiles/import-presets')
class AgentProfilePresetImport(Resource):
    @jwt_required()
    def post(self):
        """导入 zhihu-agent-sim 预设 Agent 人格"""
        user, err = _require_researcher()
        if err:
            return err

        data = request.get_json(silent=True) or {}
        password = data.get('password') or DEFAULT_AGENT_PASSWORD
        reset_existing_passwords = data.get('reset_existing_passwords', True)

        created = []
        updated = []
        skipped = []
        accounts = {}
        for item in PRESET_AGENTS:
            external_agent_id = item['id']
            profile = AgentProfile.query.filter_by(external_agent_id=external_agent_id).first()
            if profile is None:
                profile = _create_profile_from_payload(item, password=password)
                created.append(profile)
            elif reset_existing_passwords and profile.user:
                profile.user.set_password(password)
                profile.user.is_active = True
                profile.is_active = True
                updated.append(profile)
            else:
                skipped.append(external_agent_id)

            if profile and profile.user:
                accounts[external_agent_id] = {
                    'username': profile.user.username,
                    'password': password,
                }
        db.session.commit()
        return {
            'message': '预设 Agent 导入完成',
            'created_count': len(created),
            'updated_count': len(updated),
            'skipped_count': len(skipped),
            'skipped_ids': skipped,
            'accounts': accounts,
            'accounts_format': 'Save accounts as zhilu_accounts.json for zhihu-agent-sim.',
            'profiles': [p.to_dict() for p in created],
        }


@ns.route('/profiles/<int:id>')
class AgentProfileDetail(Resource):
    @jwt_required()
    @ns.expect(profile_model)
    def put(self, id):
        """更新 Agent 人格"""
        user, err = _require_researcher()
        if err:
            return err
        profile = AgentProfile.query.get_or_404(id, description='Agent profile 不存在')
        data = request.get_json() or {}
        for key in (
            'nickname', 'mbti', 'knowledge_breadth', 'emotion_style',
            'activity_level', 'expertise_domain', 'openness',
        ):
            if key in data:
                setattr(profile, key, data[key])
        if 'stance_prior' in data:
            profile.stance_prior = json.dumps(data.get('stance_prior') or {}, ensure_ascii=False)
        if 'is_active' in data:
            profile.is_active = bool(data['is_active'])
        db.session.commit()
        return {'message': 'Agent profile 更新成功', 'profile': profile.to_dict()}

    @jwt_required()
    def delete(self, id):
        """停用 Agent 人格"""
        user, err = _require_researcher()
        if err:
            return err
        profile = AgentProfile.query.get_or_404(id, description='Agent profile 不存在')
        profile.is_active = False
        if profile.user:
            profile.user.is_active = False
        db.session.commit()
        return {'message': 'Agent profile 已停用'}


@ns.route('/runs')
class AgentRunList(Resource):
    @jwt_required()
    @ns.expect(run_model)
    def post(self):
        """创建 Agent 运行批次"""
        user, err = _require_researcher()
        if err:
            return err
        data = request.get_json() or {}
        topic_id = data.get('topic_id')
        Topic.query.get_or_404(topic_id, description='话题不存在')
        experiment_id = data.get('experiment_id') or f'topic_{topic_id}_{int(datetime.utcnow().timestamp())}'
        run = AgentRun(
            experiment_id=experiment_id,
            topic_id=topic_id,
            rounds_total=data.get('rounds_total') or 0,
            params=json.dumps(data.get('params') or {}, ensure_ascii=False),
            created_by=user.id,
        )
        db.session.add(run)
        db.session.commit()
        return {'message': 'Agent run 创建成功', 'run': run.to_dict()}, 201


@ns.route('/topics/<int:topic_id>/context')
class AgentContext(Resource):
    @jwt_required()
    def get(self, topic_id):
        """查看传给 Agent 服务的上下文"""
        user, err = _require_researcher()
        if err:
            return err
        profile_id = request.args.get('agent_profile_id', type=int)
        profile = AgentProfile.query.get_or_404(profile_id, description='Agent profile 不存在')
        topic = Topic.query.get_or_404(topic_id, description='话题不存在')
        return {
            'agent': _profile_payload(profile),
            'topic': _topic_payload(topic),
            'feed': _visible_comments(
                topic_id,
                profile,
                _resolve_condition_id(profile, topic_id, request.args.get('condition_id') or 'auto'),
            ),
            'my_comment_ids': _my_comment_ids(topic_id, profile),
        }


@ns.route('/runs/<int:run_id>/turns')
class AgentTurn(Resource):
    @jwt_required()
    @ns.expect(turn_model)
    def post(self, run_id):
        """触发单个 Agent 行动一次"""
        user, err = _require_researcher()
        if err:
            return err
        run = AgentRun.query.get_or_404(run_id, description='Agent run 不存在')
        data = request.get_json() or {}
        return _execute_turn(
            run=run,
            profile_id=data.get('agent_profile_id'),
            topic_id=data.get('topic_id') or run.topic_id,
            round_index=data.get('round_index') or 0,
            params=data.get('params') or {},
            condition_id=data.get('condition_id') or 'auto',
        )


@ns.route('/runs/<int:run_id>/rounds')
class AgentRound(Resource):
    @jwt_required()
    @ns.expect(round_model)
    def post(self, run_id):
        """按顺序触发一批 Agent 各行动一次"""
        user, err = _require_researcher()
        if err:
            return err
        run = AgentRun.query.get_or_404(run_id, description='Agent run 不存在')
        data = request.get_json() or {}
        profile_ids = list(data.get('agent_profile_ids') or [])
        if data.get('shuffle'):
            random.shuffle(profile_ids)
        results = []
        for profile_id in profile_ids:
            result = _execute_turn(
                run=run,
                profile_id=profile_id,
                topic_id=data.get('topic_id') or run.topic_id,
                round_index=data.get('round_index') or 0,
                params=data.get('params') or {},
                condition_id=data.get('condition_id') or 'auto',
            )
            results.append({'agent_profile_id': profile_id, 'result': result})
        return {'results': results}


@ns.route('/runs/<int:run_id>/logs')
class AgentRunLogs(Resource):
    @jwt_required()
    def get(self, run_id):
        """查看 Agent 决策日志"""
        user, err = _require_researcher()
        if err:
            return err
        AgentRun.query.get_or_404(run_id, description='Agent run 不存在')
        logs = AgentDecisionLog.query.filter_by(run_id=run_id).order_by(AgentDecisionLog.created_at).all()
        return {'logs': [log.to_dict() for log in logs]}
