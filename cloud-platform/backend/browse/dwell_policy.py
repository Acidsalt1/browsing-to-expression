"""停留满两秒、每帖最多一次；按即时完成情况优先的后测抽样。"""
import random
from . import recall_v07,v08
POLICY='all-posts-dwell-v1'
def enabled(d):return d.get('micro',{}).get('policy')==POLICY

def initialize(d):
 d['micro']=dict(policy=POLICY,slots=[dict(post_id=p['id'],reached=False,shown=False,status='not_reached') for p in d['posts']])

def update(d,pid,event,payload,at):
 slot=next(x for x in d['micro']['slots'] if x['post_id']==pid)
 if event=='exposure' and payload.get('ratio',0)>=.5 and payload.get('visible') and payload.get('loaded'):
  slot.update(reached=True,ordinal=d['exposure_order'].index(pid)+1)
  slot.setdefault('first_reached_at',at)
  if not slot.get('closed') and not slot['shown']:slot['status']='reached'
 if event in ('input_start','comment_submit') and not slot['shown']:
  slot.update(closed=True,eligible=False,status='input_or_submit_before_show')

def completed(d):
 return set(v08.valid_pairs(d))

def preferred(d,pool):
 done=completed(d);priority=[p for p in pool if p in done]
 return priority or pool

def initialize_recall(d):
 recall_v07.initialize(d);sampling=d['sampling'];sampling.update(version=POLICY,seed=d['seed']+'-dwell-recall',draws=[])
 d.update(recall=[],recall_seen=[],paired_post=None,pair_candidates=[])
 rng=random.Random(d['seed']+'-dwell-recall')
 for g in 'ABC':
  pool=preferred(d,sampling['pools'][g])
  if pool:d['recall'].append(recall_v07.draw(d,pool,'initial_immediate_priority',g,rng))
 while len(d['recall'])<3:
  pool=preferred(d,[p for ids in sampling['pools'].values() for p in ids if p not in d['recall']])
  if not pool:break
  d['recall'].append(recall_v07.draw(d,pool,'fill_immediate_priority',None,rng))
 rng.shuffle(d['recall']);sampling.update(initial_order=list(d['recall']),immediate_completed=list(sorted(completed(d))))
 d['recall_seen']=d['recall'][:1]

def advance(d,remembered,reason):
 index=d['recall_index'];pid=d['recall'][index];before=len(d['recall'])
 target=recall_v07.advance(d,remembered,reason)
 if len(d['recall'])>before:
  reserved=set(d['recall'])|set(d['recall_seen']);reserved.discard(d['recall'][index+1])
  pool=[p for p in d['sampling']['pools'][recall_v07.group(d['states'][pid])] if p not in reserved]
  if not pool:pool=[p for ids in d['sampling']['pools'].values() for p in ids if p not in reserved]
  pool=preferred(d,pool);rng=random.Random(d['seed']+'dwell-replacement-'+str(d['recall_replacements']))
  p=rng.choice(pool);d['recall'][index+1]=p;d['recall_seen'][-1]=p
  d['sampling']['draws'][-1].update(post_id=p,candidates=pool,candidate_count=len(pool),probability=1/len(pool),reason='replacement_immediate_priority',seed=d['seed']+'dwell-replacement-'+str(d['recall_replacements']))
 return target

def metrics(d):
 rows=[]
 for phase in (1,2,3):
  slots=[s for s in d.get('micro',{}).get('slots',[]) if s.get('ordinal') and (s['ordinal']-1)//20+1==phase]
  shown=sum(bool(s.get('shown')) for s in slots);answered=sum(s.get('answers',{}).get('M1',{}).get('value') in ('1','2','3','4','5') and not s.get('answers',{}).get('M1',{}).get('missing_reason') for s in slots)
  eligible=sum(bool(s.get('eligible')) for s in slots)
  rows.append(dict(phase=phase,reached=len(slots),eligible=eligible,shown=shown,answered=answered,skipped=sum(s.get('status')=='skipped' for s in slots),unanswered=sum(s.get('shown') and not s.get('answers',{}).get('M1') for s in slots),trigger_rate=shown/len(slots) if slots else None,answer_rate=answered/shown if shown else None,strict_pairs=sum(s['post_id'] in completed(d) for s in slots)))
 return rows
