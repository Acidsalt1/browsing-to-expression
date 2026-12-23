"""V0.7 finite, auditable recall sampling."""
import random

def group(s):
    if s.get('submission_uncertain') or s.get('pending_submissions'):return 'U'
    if s.get('commented'):return 'A'
    if s.get('ever_liked') or s.get('share_success'):return 'B'
    return 'C'

def initialize(d):
    pools={g:[] for g in 'ABC'};unknown=[]
    for p in d['posts']:
        s=d['states'][p['id']]
        if not s.get('displayed'):continue
        g=group(s)
        if g=='U':unknown.append(p['id'])
        else:pools[g].append(p['id'])
    seed=d['seed']+'-v07-recall';rng=random.Random(seed)
    d.update(recall=[],extra=[],recall_index=0,recall_completed=[],recall_seen=[],recall_replacements=0)
    d['sampling']=dict(version='v0.7',seed=seed,pools=pools,unknown_posts=unknown,draws=[],outcomes=[],group_sizes={g:len(v) for g,v in pools.items()},liked_priority_pool=[id for id in pools['B'] if d['states'][id].get('ever_liked')])
    for g in 'ABC':
        pool=pools[g]
        if g=='B':pool=d['sampling']['liked_priority_pool'] or pool
        if pool:d['recall'].append(draw(d,pool,'initial',g,rng))
    while len(d['recall'])<3:
        pool=[id for ids in pools.values() for id in ids if id not in d['recall']]
        if not pool:break
        d['recall'].append(draw(d,pool,'fill',None,rng))
    rng.shuffle(d['recall']);d['sampling']['initial_order']=list(d['recall'])
    if d['recall']:d['recall_seen'].append(d['recall'][0])

def draw(d,pool,reason,group_name,rng):
    chosen=rng.choice(pool)
    d['sampling']['draws'].append(dict(post_id=chosen,reason=reason,group=group_name,candidate_count=len(pool),probability=1/len(pool),candidates=list(pool)))
    return chosen

def advance(d,remembered,reason):
    id=d['recall'][d['recall_index']];sampling=d['sampling'];s=d['states'][id]
    sampling['outcomes'].append(dict(post_id=id,remembered=remembered,reason=reason,group=group(s)))
    if remembered:d['recall_completed'].append(id)
    elif reason in ('skipped','not_remembered') and d['recall_replacements']<3 and len(d['recall_seen'])<6:
        excluded=set(d['recall'])|set(d['recall_seen'])
        pool=[p for p in sampling['pools'].get(group(s),[]) if p not in excluded]
        if not pool:pool=[p for ids in sampling['pools'].values() for p in ids if p not in excluded]
        if pool:
            rng=random.Random(sampling['seed']+'-replacement-'+str(d['recall_replacements']))
            replacement=draw(d,pool,reason,group(s),rng)
            d['recall_replacements']+=1
            # Insert at the current slot, preserving all reserved initial candidates.
            d['recall'].insert(d['recall_index']+1,replacement)
    d['recall_index']+=1
    if len(d['recall_completed'])>=3 or d['recall_index']>=len(d['recall']) or len(d['recall_seen'])>=6:return 'completed'
    d['recall_seen'].append(d['recall'][d['recall_index']])
    return 'recall'
