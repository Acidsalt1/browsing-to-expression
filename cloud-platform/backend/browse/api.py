import csv
import io
import json
import math
import os
import random
import uuid
from datetime import datetime
from functools import wraps

from flask import Blueprint, request, jsonify, abort, Response, current_app, send_from_directory
from flask_jwt_extended import jwt_required, get_jwt_identity, create_access_token
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from werkzeug.utils import secure_filename
from models import db
from models.user import User
from .questions import PRE, END, CORE, DISCUSSION, WHY_C, WHY_N, LIKE, SHARE, MISSING, recall_questions, ALL

bp = Blueprint('browse', __name__, url_prefix='/api/browse')
VERSION = 'browse-expression-v0.9'
from . import v08, v09, questions_v07, dwell_policy
MODERN=('browse-expression-v0.8',VERSION)
SUPPORTED=('browse-expression-v0.7',*MODERN)
PRE=v09.PRE
ALL=v09.ALL
from . import questions_legacy as legacy
from . import recall_v07


def now():
    return datetime.utcnow().isoformat() + 'Z'


class BrowseRecord(db.Model):
    __tablename__ = 'browse_records'
    id = db.Column(db.String(64), primary_key=True)
    kind = db.Column(db.String(24), nullable=False, index=True)
    owner = db.Column(db.String(64), index=True)
    data = db.Column(db.JSON, nullable=False)
    revision = db.Column(db.Integer, nullable=False, default=1)
    __mapper_args__ = {'version_id_col': revision}


@bp.errorhandler(StaleDataError)
def concurrent_update(error):
    db.session.rollback()
    return jsonify(error='进度已被另一请求更新，请重试当前操作'),409


@bp.errorhandler(IntegrityError)
def duplicate_update(error):
    db.session.rollback()
    return jsonify(error='记录冲突，请重试当前操作'),409


DEFAULT_CONFIG = dict(mode='test', enabled=True, real_share=False, post_count=60, recall_count=3,
                      round_id='v07-round-1', extra_count=2, team='', contact='', duration='', compensation='', retention='',
                      access_people='', deletion='', technical_logs='', purpose='', consent_version='v09-consent', micro_m2=False, attitude_claims=[])


def row(id):
    return db.session.get(BrowseRecord, str(id))


def config():
    item = row('browse-config')
    c={**DEFAULT_CONFIG, **(item.data if item else {})}
    c['recall_count']=3
    c['questionnaire_version']=VERSION
    c['micro_m2']=False
    c['consent_version']='v09-consent'
    return c


def put(id, kind, data, owner=None):
    item = row(id)
    if item:
        if item.kind != kind:
            abort(409)
        item.data = data
    else:
        item = BrowseRecord(id=id, kind=kind, owner=owner, data=data)
        db.session.add(item)
    return item


def admin(fn):
    @wraps(fn)
    @jwt_required()
    def wrapped(*args, **kwargs):
        identity = str(get_jwt_identity())
        user = db.session.get(User, int(identity)) if identity.isdigit() else None
        if not user or not user.is_active or user.role not in ('admin', 'researcher'):
            abort(403)
        return fn(*args, **kwargs)
    return wrapped


def participant(stage=None):
    identity = str(get_jwt_identity())
    item = row(identity[7:]) if identity.startswith('browse:') else None
    if not item or item.kind != 'participant':
        abort(403)
    if stage and item.data['stage'] != stage:
        abort(409, '当前阶段不能执行此操作')
    return item


def save_part(item, data):
    item.data = {**data, 'updated_at': now()}
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(item, 'data')


def event(item, event_id, type, post_id=None, payload=None, client_time=None):
    existing = row('event:' + event_id)
    if existing:
        if existing.owner != item.id:
            abort(409)
        return existing.data
    data = dict(event_id=event_id, participant_id=item.id, session_id=item.data['session_id'],
                type=type, post_id=post_id, payload=payload or {}, client_time=client_time, server_time=now())
    put('event:' + event_id, 'event', data, item.id)
    return data


def state_for(data, post_id):
    return data['states'].setdefault(str(post_id), dict(liked=False, ever_liked=False,
                   like_cancelled=False, commented=False, discussion_opened=False, displayed=False))


def owned_post(data, id):
    post = next((p for p in data['posts'] if p['id'] == str(id)), None)
    if post is None:
        abort(404)
    return post


def answer_map(data, scope):
    return {k: v for k,v in data.get('answers', {}).get(scope, {}).items() if v.get('shown', True)}


def questions(data, scope):
    if data.get('version') not in SUPPORTED:
        if scope=='pre':return legacy.PRE
        if scope=='end':return []
        return legacy.recall_questions(data['states'][scope],scope in data.get('extra',[]),answer_map(data,scope))
    if scope == 'pre':
        return v09.pre_items(data) if data.get('version')==VERSION else v08.pre_items(data) if data.get('version') in MODERN else questions_v07.PRE
    if scope == 'end':
        return []
    if scope not in data.get('recall', []):
        abort(403)
    return v09.recall(data,scope,answer_map(data,scope)) if data.get('version')==VERSION else v08.recall(data,scope,answer_map(data,scope)) if data.get('version') in MODERN else questions_v07.recall_questions(data['states'][scope],False,answer_map(data,scope))


def sync_answers(data, scope):
    """改变上游答案后清除失效分支；逐步重算，保证主原因也不会残留。"""
    answers = data.setdefault('answers', {}).setdefault(scope, {})
    for _ in range(3):
        visible = {q['id'] for q in questions(data, scope)}
        for key in list(answers):
            if key not in visible:
                answers.pop(key)
    for question in questions(data, scope):
        main_id = {'WHY_C':'WHY_MAIN','WHY_N':'WHY_MAIN','LIKE01':'LIKE_MAIN','SHARE02':'SHARE_MAIN','A1':'A2','B1':'B2'}.get(question['id'])
        selected = answers.get(question['id'], {}).get('value')
        if main_id and isinstance(selected,list):
            substantive = [v for v in selected if v not in question['exclusive']]
            if len(substantive) == 1:
                answers[main_id] = dict(value=substantive[0], shown=False, missing_reason=None, automatic=True, answered_at=now())
            elif len(substantive) > 1 and answers.get(main_id,{}).get('automatic'):
                answers.pop(main_id)
        # 若主要原因不再属于已选项，则移除旧值。
        if (question['id'].endswith('MAIN') or question['id'] in ('A2','B2')) and question['id'] in answers:
            if answers[question['id']].get('value') not in [o['value'] for o in question['options']]:
                answers.pop(question['id'])


def public_state(item):
    d = item.data
    scope = 'pre' if d['stage']=='pre' else ('end' if d['stage']=='end' else (d.get('recall', [])[d.get('recall_index',0)] if d['stage']=='recall' else None))
    visible_questions=questions(d,scope) if scope else []
    changed=False
    if scope:
        saved=d.setdefault('answers',{}).setdefault(scope,{})
        for question in visible_questions:
            if question['id'] not in saved:
                saved[question['id']]=dict(value=None,shown=True,missing_reason='pending',displayed_at=now())
                changed=True
        if changed:
            save_part(item,d)
            db.session.commit()
    micro=next((x for x in d.get('micro',{}).get('slots',[]) if x.get('shown') and not x.get('closed')),None)
    return dict(micro_candidates=[x['post_id'] for x in d.get('micro',{}).get('slots',[]) if x.get('reached') and not x.get('closed') and not x.get('shown')],micro_prompt=dict(post_id=micro['post_id'],items=[v08.M1]+([v08.M2] if d['config'].get('micro_m2') else [])) if micro else None,questionnaire_version=d.get('version'),participant_id=item.id, stage=d['stage'], config=d['config'], posts=d['posts'], states=d['states'],
                session_id=d['session_id'], nickname=d['nickname'], recall=d.get('recall',[]), extra=d.get('extra',[]),
                recall_index=d.get('recall_index',0), scope=scope,
                questions=visible_questions, answers=answer_map(d,scope) if scope else {},
                recall_completed=len(d.get('recall_completed',[])), recall_seen_count=len(d.get('recall_seen',[])),
                comments=visible_comments(d,item.id) if d['stage']=='browse' else [])


def visible_comments(d,owner):
    if d.get('version') not in SUPPORTED:
        return [r.data for r in BrowseRecord.query.filter_by(kind='comment',owner=owner).all()]
    round_key=d['config']['mode']+':'+d['config']['round_id']
    return [dict(id=r.id,post_id=r.data['post_id'],content=r.data['content'],author='匿名参与者',own=r.owner==owner,reply_to=r.data.get('reply_to')) for r in BrowseRecord.query.filter_by(kind='comment').all() if r.data.get('round_key')==round_key]


@bp.get('/config')
def get_config():
    return jsonify(config())


@bp.post('/start')
def start():
    body = request.get_json() or {}
    if body.get('adult') is not True or body.get('consent') is not True:
        return jsonify(error='未符合参与条件；未创建研究记录'), 400
    cfg = config()
    required = ('team','contact','duration','compensation','retention','access_people','deletion','technical_logs','purpose')
    if not cfg['enabled'] or (cfg['mode']=='formal' and any(not cfg[k].strip() for k in required)):
        return jsonify(error='研究尚未开放或正式说明未填写完整'), 409
    posts = [r.data for r in BrowseRecord.query.filter_by(kind='post').all()
             if r.data.get('active') and (cfg['mode']=='test') == bool(r.data.get('is_test'))]
    if cfg['mode']=='formal':
        from .questions import DOMAINS
        counts={domain:sum(p['domain']==domain for p in posts) for domain in DOMAINS}
        if cfg['post_count']!=60 or len(posts)!=60 or any(n!=15 for n in counts.values()):
            return jsonify(error='本研究要求每人浏览全部60条：请启用每类15条正式材料，并将浏览数量设为60',domain_counts=counts),409
    if not posts:
        return jsonify(error='没有可用材料，请研究者先导入图文帖子'), 409
    if len(posts)!=60 or any(sum(p['domain']==domain for p in posts)!=15 for domain in __import__('browse.questions',fromlist=['DOMAINS']).DOMAINS):
        return jsonify(error='V0.7需要四类各15条，共60条材料'),409
    cfg['post_count']=60
    seed = uuid.uuid4().hex
    rng = random.Random(seed)
    rng.shuffle(posts)
    posts = [{**p,'comments':[]} for p in posts]
    id = str(uuid.uuid4())
    d = dict(stage='pre', nickname='知论访客-'+id[:6], session_id=str(uuid.uuid4()), config=cfg,
             version=VERSION, consent_version=cfg['consent_version'], consent_at=now(), adult=True, consent=True,
             posts=posts, states={}, answers={}, seed=seed, created_at=now())
    for p in posts:
        state_for(d,p['id'])
    d['attitude_claims']=cfg.get('attitude_claims',[])
    dwell_policy.initialize(d)
    item = put(id,'participant',d)
    db.session.commit()
    return jsonify(token=create_access_token(identity='browse:'+id, expires_delta=False), **public_state(item))


@bp.get('/state')
@jwt_required()
def get_state():
    item=participant()
    if item.data['stage']=='end':
        d=dict(item.data)
        d.update(stage='completed',completed_at=now())
        save_part(item,d)
        db.session.commit()
    return jsonify(public_state(item))


@bp.post('/events')
@jwt_required()
def events():
    item = participant('browse')
    d = dict(item.data)
    allowed = {'exposure','detail_open','detail_close','discussion_open','discussion_close','input_start',
               'page_hidden','page_visible','refresh','offline','online','share_open','share_copy','share_invoked','share_failed','leave',
               'comment_submit','comment_failed','like_request','like_failed','input_focus','comments_presented','image_loaded'}
    batch = (request.get_json() or {}).get('events',[])
    if not isinstance(batch,list) or len(batch)>200:
        abort(400)
    for e in batch:
        if e.get('type') not in allowed or not isinstance(e.get('event_id'),str) or len(e['event_id'])>64:
            abort(400)
        if e['type'].startswith('share_') and not d['config']['real_share']:
            abort(400)
        pid = e.get('post_id')
        if pid is not None:
            owned_post(d,pid)
            s = state_for(d,pid)
            if e['type']=='exposure' and (d.get('version') not in SUPPORTED or ((e.get('payload') or {}).get('ratio',0)>=.5 and (e.get('payload') or {}).get('visible') is True and (e.get('payload') or {}).get('loaded') is True)):
                if not s['displayed']:
                    d.setdefault('exposure_order',[]).append(pid)
                    s['first_exposure_at']=now()
                s['displayed'] = True
            if e['type']=='discussion_open':
                s['discussion_opened'] = True
            if e['type']=='detail_open':
                if s.get('first_enter_at'):
                    s.setdefault('reentries',[]).append(now())
                    if not s.get('commented'):s['returned_before_comment']=True
                else:s['first_enter_at']=now()
            if e['type']=='input_start':
                s['input_started']=True
                s.setdefault('first_input_at',now())
            if e['type']=='comment_submit':s.setdefault('pending_submissions',[]).append((e.get('payload') or {}).get('action_id'))
            if e['type']=='comment_failed':
                s['submit_failed']=True
                if isinstance((e.get('payload') or {}).get('reason'),int) and (e.get('payload') or {})['reason']<500:s['pending_submissions']=[]
                else:s['submission_uncertain']=True
        # 白名单限制载荷；研究日志中不接收草稿全文。
        payload = {k:v for k,v in (e.get('payload') or {}).items() if k in ('ratio','duration_ms','visible','width','columns','rank','channel','reason','column','x','y','loaded','comment_ids','action_id')}
        event(item,e['event_id'],e['type'],pid,payload,e.get('client_time'))
        if d.get('version') in MODERN and pid:
            update_v08(d,item.id,e,payload)
    save_part(item,d)
    db.session.commit()
    return jsonify(ok=True,micro_candidates=[x['post_id'] for x in d.get('micro',{}).get('slots',[]) if x.get('reached') and not x.get('closed') and not x.get('shown')])


@bp.post('/action')
@jwt_required()
def action():
    item = participant('browse')
    d = dict(item.data)
    b = request.get_json() or {}
    pid = str(b.get('post_id'))
    owned_post(d,pid)
    eid = b.get('event_id')
    if not isinstance(eid,str) or not 1<=len(eid)<=64:
        abort(400)
    previous = row('event:'+eid)
    if previous:
        if previous.owner != item.id:
            abort(409)
        return jsonify(ok=True, state=d['states'][pid], duplicate=True)
    s = state_for(d,pid)
    if b.get('type')=='like':
        if type(b.get('liked')) is not bool:
            abort(400)
        desired = b['liked']
        if s['liked'] and not desired:
            s['like_cancelled'] = True
        s['liked'] = desired
        s['ever_liked'] |= desired
        s.setdefault('like_history',[]).append(dict(liked=desired,at=now()))
        event(item,eid,'like_success' if desired else 'unlike_success',pid,dict(state=desired))
    elif b.get('type')=='comment':
        content = str(b.get('content','')).strip()
        if not content or len(content)>5000:
            return jsonify(error='评论需为1—5000字'),400
        parent=b.get('reply_to')
        if parent and not any(c['id']==parent and c['post_id']==pid for c in visible_comments(d,item.id)):abort(400)
        comment = dict(id=eid, post_id=pid, participant_id=item.id, content=content, submitted_at=now(),reply_to=parent,round_key=d['config']['mode']+':'+d['config'].get('round_id','legacy'))
        put('comment:'+eid,'comment',comment,item.id)
        s['commented'] = True
        s['pending_submissions']=[]
        s['submission_uncertain']=False
        s.setdefault('first_comment_at',comment['submitted_at'])
        event(item,eid,'comment_success',pid,dict(comment_id=eid))
    else:
        abort(400)
    d.setdefault('known_history',[]).append(dict(at=now(),post_id=pid,type=b['type'],liked=s.get('liked') if b['type']=='like' else None))
    save_part(item,d)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error='操作冲突，请刷新后重试'),409
    return jsonify(ok=True,state=s)


@bp.put('/answer')
@jwt_required()
def answer():
    item = participant()
    d = dict(item.data)
    b = request.get_json() or {}
    scope = str(b.get('scope'))
    if not ((d['stage']=='pre' and scope=='pre') or (d['stage']=='end' and scope=='end') or
            (d['stage']=='recall' and scope in d['recall'] and (d['recall'].index(scope)==d['recall_index'] if d.get('version') in SUPPORTED else d['recall'].index(scope)<=d['recall_index']))):
        abort(409)
    question = next((q for q in questions(d,scope) if q['id']==b.get('item_id')),None)
    if not question:
        abort(400)
    value, missing = b.get('value'), b.get('missing_reason')
    if missing:
        if missing not in ({**MISSING,'not_encountered':'没遇到过','no_view':'尚未形成看法'} if d.get('version') in SUPPORTED else legacy.MISSING):
            abort(400)
        value = None
    elif question['kind']=='integer':
        if type(value) is not int or not question['min']<=value<=question['max']:abort(400)
    elif question['kind']=='matrix':
        if not isinstance(value,dict) or any(k not in question['rows'] or v not in ['1','2','3','4','5'] for k,v in value.items()):abort(400)
    elif question['kind']=='text':
        if not isinstance(value,str) or len(value)>5000:
            abort(400)
    else:
        allowed = [o['value'] for o in question['options']]
        if question['kind']=='multi':
            if not isinstance(value,list) or not value or len(value)!=len(set(value)) or any(v not in allowed for v in value):
                abort(400)
            if question.get('max_choices') and len(value)>question['max_choices']:abort(400)
            if any(v in question['exclusive'] for v in value) and len(value)>1:
                abort(400)
        elif value not in allowed:
            abort(400)
    answers = d.setdefault('answers',{}).setdefault(scope,{})
    old = answers.get(question['id'],{})
    answers[question['id']] = dict(value=value, missing_reason=missing, other=str(b.get('other',''))[:2000],
                shown=True, displayed_at=old.get('displayed_at',now()), answered_at=now(), changes=old.get('changes',0)+1)
    event(item,str(uuid.uuid4()),'answer_saved',scope,dict(item_id=question['id'],answer=answers[question['id']]))
    if d.get('version') in SUPPORTED and scope!='pre' and (value=='memory_conflict' or isinstance(value,list) and 'memory_conflict' in value or question['id']=='G1' and value=='3'):
        state_for(d,scope)['recall_conflict']=True
        d.setdefault('recall_conflicts',[]).append(dict(post_id=scope,item_id=question['id'],at=now()))
    else:
        sync_answers(d,scope)
    if d.get('version') in SUPPORTED and scope!='pre' and (state_for(d,scope).get('recall_conflict') or question['id']=='H1' and (missing or value not in ('0','1'))):
        reason='memory_conflict' if state_for(d,scope).get('recall_conflict') else 'skipped' if missing else 'not_remembered'
        d['stage']=(dwell_policy.advance if dwell_policy.enabled(d) else v08.advance if d.get('version') in MODERN else recall_v07.advance)(d,False,reason)
        if d['stage']=='completed':d['completed_at']=now()
    save_part(item,d)
    db.session.commit()
    return jsonify(public_state(item))


def select_sample(d):
    return (recall_v07.initialize if d.get('version') in SUPPORTED else legacy_select_sample)(d)


def legacy_select_sample(d):
    rng = random.Random(d['seed']+'recall')
    pool = [p['id'] for p in d['posts'] if d['states'][p['id']]['displayed']]
    yes = [id for id in pool if d['states'][id]['commented']]
    no = [id for id in pool if id not in yes]
    n = min(d['config']['recall_count'],len(pool))
    chosen=[]
    stratified = bool(yes and no and n>=2)
    if stratified:
        chosen=[rng.choice(yes),rng.choice(no)]
    chosen += rng.sample([id for id in pool if id not in chosen], n-len(chosen))
    # 纳入概率与阶段条件概率同时保存；抽样算法版本固定。
    probabilities={}
    for id in pool:
        if stratified:
            group = yes if id in yes else no
            probabilities[id] = 1/len(group)+(1-1/len(group))*(n-2)/(len(pool)-2) if len(pool)>2 else 1
        else:
            probabilities[id] = n/len(pool)
    liked=[id for id in chosen if d['states'][id]['ever_liked']]
    en=min(d['config']['extra_count'],len(chosen))
    extra=[rng.choice(liked)] if liked and en else []
    extra += rng.sample([id for id in chosen if id not in extra],en-len(extra))
    ep={id: ((1/len(liked)+(1-1/len(liked))*(en-1)/(len(chosen)-1)) if id in liked else (en-1)/(len(chosen)-1))
        if liked and en and len(chosen)>1 else (en/len(chosen) if chosen else 0) for id in chosen}
    d.update(recall=chosen,extra=extra,recall_index=0,sampling=dict(version='stratified-v1',seed=d['seed']+'recall',
             pool=pool,comment_pool=yes,no_comment_pool=no,order=chosen,probabilities=probabilities,
             extra_pool=chosen,like_pool=liked,extra_order=extra,extra_conditional_probabilities=ep))


@bp.post('/next')
@jwt_required()
def next_stage():
    item = participant()
    d = dict(item.data)
    body=request.get_json(silent=True) or {}
    if body.get('expected_stage') and (body['expected_stage']!=d['stage'] or (d['stage']=='recall' and body.get('expected_index')!=d.get('recall_index',0))):
        return jsonify(public_state(item))
    if d['stage']=='pre':
        scope='pre'
        target='browse'
    elif d['stage']=='browse':
        for state in d['states'].values():
            state['liked_at_browse_end']=state['liked']
        (dwell_policy.initialize_recall if dwell_policy.enabled(d) else v08.initialize_recall if d.get("version") in MODERN else recall_v07.initialize if d.get("version") in SUPPORTED else legacy_select_sample)(d)
        d['browse_ended_at']=now()
        for slot in d.get('micro',{}).get('slots',[]):
            if slot.get('shown') and not slot.get('closed'):slot.update(closed=True,status='unanswered_at_end')
        scope=None
        target='recall' if d['recall'] else 'completed'
    elif d['stage']=='recall':
        scope=d['recall'][d['recall_index']]
        if d.get('version') in SUPPORTED:
            h=answer_map(d,scope).get('H1',{})
            remembered=h.get('value') in ('0','1') and not h.get('missing_reason') and not d['states'][scope].get('recall_conflict')
            reason='completed' if remembered else 'memory_conflict' if d['states'][scope].get('recall_conflict') else 'skipped' if h.get('missing_reason') or h.get('value') is None else 'not_remembered'
            target=(dwell_policy.advance if dwell_policy.enabled(d) else v08.advance if d.get('version') in MODERN else recall_v07.advance)(d,remembered,reason)
        else:
            target='recall' if d['recall_index']+1<len(d['recall']) else 'completed'
            d['recall_index']+= (target=='recall')
    elif d['stage']=='end':
        scope=None
        target='completed'
    else:
        abort(409)
    if scope:
        for q in questions(d,scope):
            a=d.setdefault('answers',{}).setdefault(scope,{}).setdefault(q['id'],dict(value=None,shown=True,missing_reason='skipped',answered_at=now()))
            if a.get('missing_reason')=='pending':
                a.update(missing_reason='skipped',answered_at=now())
    d['stage']=target
    if target=='completed':
        d['completed_at']=now()
    save_part(item,d)
    db.session.commit()
    return jsonify(public_state(item))


@bp.post('/back')
@jwt_required()
def back():
    item=participant()
    d=dict(item.data)
    if d.get('version') in SUPPORTED:abort(409,'请完成当前帖子的回顾后继续')
    if d['stage']=='end' and d.get('recall'):
        d['stage']='recall'
        d['recall_index']=len(d['recall'])-1
    elif d['stage']=='recall' and d['recall_index']>0:
        d['recall_index']-=1
    else:
        abort(409)
    save_part(item,d)
    db.session.commit()
    return jsonify(public_state(item))


@bp.post('/withdraw')
@jwt_required()
def withdraw():
    item=participant()
    d=dict(item.data)
    d['stage']='withdrawn'
    d['withdrawn_at']=now()
    save_part(item,d)
    db.session.commit()
    return jsonify(ok=True)


@bp.post('/deletion-request')
@jwt_required()
def deletion_request():
    item=participant()
    put('delete:'+item.id,'deletion_request',dict(participant_id=item.id,requested_at=now(),status='pending'),item.id)
    db.session.commit()
    return jsonify(ok=True)


@bp.get('/admin')
@admin
def admin_data():
    return jsonify(config=config(), posts=[r.data for r in BrowseRecord.query.filter_by(kind='post').all()],
                   participants=[dict(id=r.id,nickname=r.data['nickname'],stage=r.data['stage'],created_at=r.data['created_at'],is_test=r.data['config']['mode']=='test') for r in BrowseRecord.query.filter_by(kind='participant').all()],
                   deletion_requests=[r.data for r in BrowseRecord.query.filter_by(kind='deletion_request').all()])


@bp.put('/admin/config')
@admin
def admin_config():
    b=request.get_json() or {}
    c={**config(), **{k:v for k,v in b.items() if k in DEFAULT_CONFIG}}
    claims=c.get('attitude_claims',[])
    if not isinstance(claims,list) or len(claims)>5 or claims and len(claims)<3:abort(400,'具体主张须为3至5项，或留空')
    if any(not isinstance(x,dict) or not isinstance(x.get('id'),str) or not x['id'].isalnum() or not isinstance(x.get('text'),str) or not x['text'].strip() or not isinstance(x.get('post_ids'),list) or not x['post_ids'] for x in claims):abort(400,'每个主张需稳定字母数字id、文本和关联帖子post_ids')
    if len({x['id'] for x in claims})!=len(claims):abort(400,'主张id不能重复')
    if type(c.get('micro_m2')) is not bool:abort(400)
    if c['mode'] not in ('test','formal') or any(type(c[k]) is not bool for k in ('enabled','real_share')):
        abort(400)
    for k,limit in [('post_count',100),('recall_count',3),('extra_count',2)]:
        if type(c[k]) is not int or not 1<=c[k]<=limit:
            abort(400)
    for k in DEFAULT_CONFIG:
        if isinstance(DEFAULT_CONFIG[k],str) and not isinstance(c[k],str):
            abort(400)
    put('browse-config','config',c)
    db.session.commit()
    return jsonify(c)


@bp.post('/admin/posts')
@admin
def admin_posts():
    posts=(request.get_json() or {}).get('posts')
    if not isinstance(posts,list) or not 1<=len(posts)<=100:
        abort(400)
    from .questions import DOMAINS
    result=[]
    for p in posts:
        if not isinstance(p,dict) or not str(p.get('title','')).strip() or p.get('domain') not in DOMAINS:
            abort(400,'标题和有效领域必填')
        images=p.get('images',[])
        if not isinstance(images,list) or len(images)>20 or any(not isinstance(u,str) or not (u.startswith('/api/browse/media/') or u.startswith('https://')) for u in images):
            abort(400,'图片地址必须是上传图片或HTTPS地址')
        comments=p.get('comments',[])
        if not isinstance(comments,list) or any(not isinstance(c,dict) or not isinstance(c.get('content'),str) for c in comments):
            abort(400,'评论材料格式错误')
        counts={}
        for key in ('like_count','comment_count'):
            value=p.get(key)
            if value=='':
                value=None
            if value is not None and (type(value) is not int or value<0 or value>9007199254740991):
                abort(400,'点赞量和原帖评论量应为非负整数；未知时留空')
            counts[key]=value
            display=p.get(key+'_display')
            if display is not None and (not isinstance(display,str) or len(display)>40):
                abort(400,'计数显示值格式错误')
            approx=p.get(key+'_approximate',False)
            if type(approx) is not bool:
                abort(400,'计数精度标记格式错误')
            counts[key+'_display']=display
            counts[key+'_approximate']=approx
        id=str(p.get('id') or uuid.uuid4())
        annotations={k:p.get(k,'') for k in ('issue','original_stance','controversy','invites_comment')}
        if any(not isinstance(v,(str,bool)) for v in annotations.values()):abort(400,'材料标注格式错误')
        data=dict(annotations=annotations,id=id,title=str(p['title'])[:200],content=str(p.get('content',''))[:30000],domain=p['domain'],
                  author=str(p.get('author','知论编辑'))[:80],images=images,comments=comments,active=bool(p.get('active',True)),
                  is_test=bool(p.get('is_test',True)),material_version=str(uuid.uuid4()),updated_at=now(),**counts)
        put(id,'post',data)
        result.append(data)
    db.session.commit()
    return jsonify(posts=result)


@bp.post('/admin/upload')
@admin
def upload():
    from PIL import Image, ImageOps, UnidentifiedImageError
    f=request.files.get('file')
    if not f or request.content_length and request.content_length>12*1024*1024:
        abort(400,'请选择12MB以内图片')
    try:
        im=Image.open(f.stream)
        if im.width*im.height>40000000:
            abort(400,'图片尺寸过大')
        im.load()
        im=ImageOps.exif_transpose(im).convert('RGB')
        im.thumbnail((2400,2400))
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError):
        abort(400,'无效图片')
    folder=os.environ.get('BROWSE_MEDIA_ROOT',os.path.join(current_app.root_path,'uploads','browse'))
    os.makedirs(folder,exist_ok=True)
    name=uuid.uuid4().hex+'.jpg'
    im.save(os.path.join(folder,name),quality=90)
    return jsonify(url='/api/browse/media/'+name)


@bp.get('/media/<name>')
def media(name):
    if secure_filename(name)!=name:
        abort(404)
    # Windows registry MIME mappings can report WebP as application/octet-stream.
    image_types={'.webp':'image/webp','.jpg':'image/jpeg','.jpeg':'image/jpeg',
                 '.png':'image/png','.gif':'image/gif','.svg':'image/svg+xml'}
    return send_from_directory(os.environ.get('BROWSE_MEDIA_ROOT',os.path.join(current_app.root_path,'uploads','browse')),name,
                               mimetype=image_types.get(os.path.splitext(name)[1].lower()))


@bp.get('/shared/<id>')
def shared(id):
    r=row(id)
    if not r or r.kind!='post' or not r.data['active'] or not config()['real_share']:
        abort(404)
    return jsonify({k:v for k,v in r.data.items() if k in ('id','title','content','images','author','domain','like_count','comment_count')})


@bp.get('/admin/trace/<id>')
@admin
def trace(id):
    r=row(id)
    if not r or r.kind!='participant':
        abort(404)
    return jsonify(participant=r.data,records=[dict(kind=x.kind, data=x.data) for x in BrowseRecord.query.filter_by(owner=id).all()])


@bp.delete('/admin/participants/<id>')
@admin
def delete_participant(id):
    r=row(id)
    if not r or r.kind!='participant':
        abort(404)
    BrowseRecord.query.filter_by(owner=id).delete(synchronize_session=False)
    db.session.delete(r)
    db.session.commit()
    return jsonify(ok=True)


@bp.get('/admin/export/<dataset>')
@admin
def export(dataset):
    participants=BrowseRecord.query.filter_by(kind='participant').all()
    records=[]
    if dataset=='participants':
        records=[dict(participant_id=r.id,**{k:v for k,v in r.data.items() if k not in ('answers','states','posts')}) for r in participants]
    elif dataset=='behaviors':
        for r in participants:
            for i,p in enumerate(r.data['posts']):
                a=r.data.get('answers',{}).get(p['id'],{})
                summary={name:a.get(key,{}).get('value') for name,key in [('like_reason','LIKE01'),('like_main_reason','LIKE_MAIN'),('share_intent','SHARE01'),('share_reason','SHARE02'),('share_main_reason','SHARE_MAIN'),('share_channel','SHARE03'),('v07_like_reason','L1'),('v07_share_intent','S0'),('v07_share_reason','S1')]}
                records.append(dict(participant_id=r.id,post_id=p['id'],session_id=r.data['session_id'],rank=i+1,
                    material_version=p['material_version'],extra_module_selected=p['id'] in r.data.get('extra',[]),
                    material_like_count=p.get('like_count'),material_comment_count=p.get('comment_count'),
                    material_like_display=p.get('like_count_display'),material_comment_display=p.get('comment_count_display'),
                    material_like_approximate=p.get('like_count_approximate',False),material_comment_approximate=p.get('comment_count_approximate',False),
                    loaded_material_comments=len(p.get('comments',[])),
                    **r.data['states'][p['id']],**summary))
    elif dataset=='answers':
        all_items=PRE+CORE+DISCUSSION+[WHY_C,WHY_N]+LIKE+SHARE+END
        for r in participants:
            for scope in ['pre']+r.data.get('recall',[])+['end']:
                answers=r.data.get('answers',{}).get(scope,{})
                possible=((v09.pre_items(r.data) if r.data.get('version')==VERSION else v08.pre_items(r.data) if r.data.get('version') in MODERN else questions_v07.PRE) if scope=='pre' else [] if scope=='end' else [x for x in (v09.ALL if r.data.get('version')==VERSION else v08.ALL) if x['id'] not in {p['id'] for p in (v09.PRE if r.data.get('version')==VERSION else v08.PRE)}]) if r.data.get('version') in SUPPORTED else (legacy.PRE if scope=='pre' else legacy.END if scope=='end' else legacy.CORE+legacy.DISCUSSION+[legacy.WHY_C,legacy.WHY_N]+legacy.LIKE+legacy.SHARE)
                for q in possible:
                    a=answers.get(q['id'],dict(value=None,shown=False,missing_reason='not_shown'))
                    records.append(dict(participant_id=r.id,session_id=r.data['session_id'],post_id=None if scope in ('pre','end') else scope,
                                        questionnaire_version=r.data.get('version',VERSION),item_id=q['id'],**a))
                for key in ('WHY_MAIN','LIKE_MAIN','SHARE_MAIN','A2','B2'):
                    if key in answers:
                        records.append(dict(participant_id=r.id,post_id=scope,questionnaire_version=r.data.get('version',VERSION),item_id=key,**answers[key]))
    elif dataset in ('user_profile','exposure_snapshot','psychological_state','behavior_outcome','survey_metadata'):
        for r in participants:
            d=r.data
            if dataset=='user_profile': records.append(dict(participant_id=r.id,answers=d.get('answers',{}).get('pre',{})))
            elif dataset=='exposure_snapshot': records.extend(dict(participant_id=r.id,**x) for x in d.get('exposure_snapshots',[]))
            elif dataset=='psychological_state': records.append(dict(participant_id=r.id,micro=d.get('micro'),recall={k:v for k,v in d.get('answers',{}).items() if k!='pre'}))
            elif dataset=='behavior_outcome': records.extend(dict(participant_id=r.id,post_id=p,**x) for p,x in d['states'].items())
            else: records.append(dict(participant_id=r.id,sampling=d.get('sampling'),micro=d.get('micro')))
    elif dataset=='micro_metrics':
        records=[dict(participant_id=r.id,policy=r.data.get('micro',{}).get('policy','three-random-slots'),**m) for r in participants for m in dwell_policy.metrics(r.data)]
    elif dataset=='sampling':
        records=[dict(participant_id=r.id,**r.data['sampling']) for r in participants if 'sampling' in r.data]
    elif dataset in ('events','comments','deletion_requests'):
        kind={'events':'event','comments':'comment','deletion_requests':'deletion_request'}[dataset]
        records=[r.data for r in BrowseRecord.query.filter_by(kind=kind).all()]
    else:
        abort(404)
    columns=list(dict.fromkeys(k for r in records for k in r)) or ['participant_id']
    stream=io.StringIO()
    writer=csv.DictWriter(stream,fieldnames=columns)
    writer.writeheader()
    for r in records:
        out={k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()}
        out={k:("'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v) for k,v in out.items()}
        writer.writerow(out)
    return Response('\ufeff'+stream.getvalue(),mimetype='text/csv',headers={'Content-Disposition':f'attachment; filename=browse-{dataset}.csv'})


def update_v08(d,owner,e,payload):
    pid=e['post_id'];state=d['states'][pid];at=now()
    if e['type']=='exposure':state['latest_visibility']={**payload,'at':at}
    if dwell_policy.enabled(d):dwell_policy.update(d,pid,e['type'],payload,at)
    if e['type']=='exposure' and state.get('displayed'):
        ordinal=d['exposure_order'].index(pid)+1
        if not dwell_policy.enabled(d):
            for slot in d['micro']['slots']:
                if ordinal==slot['ordinal'] and not slot.get('closed'):
                    slot.update(reached=True,post_id=pid)
                    if not slot['shown']:slot['status']='reached'
        if payload.get('ratio',0)>=.5 and payload.get('visible') and payload.get('loaded'):
            p=owned_post(d,pid)
            comments=[c for c in visible_comments(d,owner) if not c.get('own') and c['post_id']==pid and c['id'] in state.get('presented_comments',[])]
            d.setdefault('exposure_snapshots',[]).append(dict(at=at,post_id=pid,post={k:p.get(k) for k in ('id','title','content','images','domain','material_version')},comments=comments))
    if e['type']=='comments_presented':
        state['presented_comments']=payload.get('comment_ids',[])
        p=owned_post(d,pid)
        comments=[c for c in visible_comments(d,owner) if not c.get('own') and c['post_id']==pid and c['id'] in state['presented_comments']]
        d.setdefault('exposure_snapshots',[]).append(dict(at=at,post_id=pid,post={k:p.get(k) for k in ('id','title','content','images','domain','material_version')},comments=comments))
    if not dwell_policy.enabled(d) and (e['type'] in ('input_start','comment_submit','detail_close') or e['type']=='exposure' and payload.get('ratio',0)<.5):
        for slot in d['micro']['slots']:
            if slot.get('post_id')==pid and not slot['shown']:slot.update(closed=True,status='ineligible_before_show',eligible=False)

@bp.post('/micro/show')
@jwt_required()
def micro_show():
    item=participant('browse');d=dict(item.data);b=request.get_json() or {};pid=str(b.get('post_id'));state=state_for(d,pid)
    slot=next((x for x in d.get('micro',{}).get('slots',[]) if x.get('post_id')==pid),None)
    if not slot or slot.get('closed'):return jsonify(shown=False,terminal=True)
    if state.get('input_started') or state.get('commented'):
        slot.update(closed=True,eligible=False,status='input_or_comment_before_show');save_part(item,d);db.session.commit();return jsonify(shown=False,terminal=True)
    if not state.get('displayed'):return jsonify(shown=False,terminal=False)
    if any(x.get('shown') and not x.get('closed') for x in d['micro']['slots']):return jsonify(shown=False,terminal=False)
    evidence=state.get('latest_visibility',{})
    if not (evidence.get('ratio',0)>=.5 and evidence.get('loaded') and evidence.get('visible')):return jsonify(shown=False,terminal=False)
    if type(b.get('continuous_ms')) not in (int,float) or b['continuous_ms']<2000 or not b.get('visible'):return jsonify(shown=False,terminal=False)
    slot.update(shown=True,eligible=True,status='shown',shown_at=now(),continuous_ms=b['continuous_ms'])
    save_part(item,d);db.session.commit();return jsonify(shown=True,prompt=dict(post_id=pid,items=[v08.M1]+([v08.M2] if d['config'].get('micro_m2') else [])))

@bp.post('/micro/answer')
@jwt_required()
def micro_answer():
    item=participant('browse');d=dict(item.data);b=request.get_json() or {};pid=str(b.get('post_id'))
    slot=next((x for x in d.get('micro',{}).get('slots',[]) if x.get('post_id')==pid and x.get('shown') and not x.get('closed')),None)
    if not slot:abort(409)
    key=b.get('item_id','M1');value=b.get('value');missing=b.get('missing_reason')
    if key not in (['M1','M2'] if d['config'].get('micro_m2') else ['M1']):abort(400)
    if missing not in (None,'skipped','refused'):abort(400)
    if not missing and value not in (['1','2','3','4','5'] if key=='M1' else ['0','1','2','3']):abort(400)
    slot.setdefault('answers',{})[key]=dict(value=None if missing else value,missing_reason=missing,at=now())
    if key=='M2' or not d['config'].get('micro_m2') or missing:slot.update(closed=True,status='answered' if not missing else 'skipped')
    save_part(item,d);db.session.commit();return jsonify(ok=True)
