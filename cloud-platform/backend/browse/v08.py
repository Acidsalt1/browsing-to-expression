"""V0.8: prospective probes, paired recall, and time-safe model inputs."""
import copy,itertools,random
from . import questions_v07 as old
q,scale=old.q,old.scale
PRE=copy.deepcopy(old.PRE)
PRE += [q('P8','过去7天，你平均每天使用社交媒体多长时间？',['未使用','不足30分钟','30分钟至不足1小时','1至不足2小时','2至不足4小时','4小时及以上','记不清']),q('P9','过去7天，你最常使用哪些平台浏览内容？最多选3项。',['小红书','抖音','快手','微博','微信','哔哩哔哩','知乎','其他','未使用'],'multi',[8],3)]
for i,text in enumerate(['看到感兴趣的内容时，我通常会主动发表自己的看法。','即使有自己的看法，我通常也只浏览，不发表评论。','我会因为担心别人对我的评价而放弃发表评论。','当评论区出现争执时，我通常会避免参与讨论。','即使我的看法和大多数评论不同，我仍愿意说出自己的观点。','我通常能用文字把自己的看法说清楚。','我会用点赞表达态度，之后就不再写评论。','我有过已经写好评论、最后却没有发出去的经历。'],1):
 x=scale('U'+str(i),text,['完全不符合','非常符合'],False);x['help']='回想过去30天使用社交媒体的情况。';x['missing'].update(not_encountered='没遇到过这种情况',forgot='记不清');PRE.append(x)
M1=scale('M1','此刻，你有多想给这条帖子写评论？',['完全不想','非常想'],False)
for o,label in zip(M1['options'],['完全不想','不太想','一般','比较想','非常想']):o['label']=o['value']+' '+label
M2=q('M2','此刻，你是否已经打算写评论？',['没考虑过','考虑后决定不写','还没决定','已经打算写'])
PAIR=copy.deepcopy(M1);PAIR.update(id='PAIR_M1',text='回想刚才屏幕上出现简短提问的那一刻，你当时有多想给这条帖子写评论？');PAIR['missing']['forgot']='记不清'
ALL=PRE+old.ALL[len(old.PRE):]+[PAIR]

def pre_items(d):
 items=copy.deepcopy(PRE)
 for c in d.get('attitude_claims',[]):
  x=q('ATT_'+c['id'],'你在多大程度上认同“'+c['text']+'”？');x['options']=[dict(value=str(i),label=str(i)+(' 完全不认同' if i==1 else ' 中立' if i==4 else ' 完全认同' if i==7 else '')) for i in range(1,8)];x['missing'].update(unknown='不了解',no_view='尚未形成看法');items.append(x)
  a=d.get('answers',{}).get('pre',{}).get(x['id'],{})
  if not a.get('missing_reason') and a.get('value') in ('1','2','3','4','5','6','7'):items.append(scale(x['id']+'_certainty','你对这个看法有多确定？',['完全不确定','非常确定'],False))
 return items

def recall(d,pid,answers):
 items=old.recall_questions(d['states'][pid],False,answers)
 if d.get('paired_post')==pid and any(x['id']=='H2' for x in items):
  items=[x for x in items if x['id']!='Q12'];items.insert(1,copy.deepcopy(PAIR))
 return items

def initialize_probes(d):
 combos=[c for c in itertools.product(range(6,21),range(21,41),range(41,61)) if c[1]-c[0]>=6 and c[2]-c[1]>=6]
 seed=d['seed']+'-v08-probe';chosen=random.Random(seed).choice(combos)
 d['micro']=dict(seed=seed,slots=[dict(ordinal=n,reached=False,shown=False,status='not_reached') for n in chosen])

def valid_pairs(d):
 result=[]
 for s in d.get('micro',{}).get('slots',[]):
  p=s.get('post_id');a=s.get('answers',{}).get('M1',{});state=d['states'].get(p,{})
  conflict=any(state.get(k) and state[k]<=a.get('at','') for k in ('first_input_at','first_comment_at'))
  if s.get('shown') and not a.get('missing_reason') and a.get('value') in ('1','2','3','4','5') and not conflict:result.append(p)
 return result

def initialize_recall(d):
 from . import recall_v07
 recall_v07.initialize(d);rng=random.Random(d['seed']+'-v08-pair');valid=[p for p in valid_pairs(d) if any(p in pool for pool in d['sampling']['pools'].values())];d['pair_candidates']=valid;d['paired_post']=None
 if valid:
  p=rng.choice(valid);g=recall_v07.group(d['states'][p]);oldslot=next((i for i,k in enumerate(d['recall']) if recall_v07.group(d['states'][k])==g),0)
  d['recall'][oldslot]=p;d['paired_post']=p
  d['sampling']['paired_initial']=dict(post_id=p,candidates=valid,probability=1/len(valid))
 rng.shuffle(d['recall']);d['recall_seen']=d['recall'][:1];d['sampling'].update(version='v0.8',initial_order=list(d['recall']),pair_candidates=valid)

def advance(d,remembered,reason):
 from . import recall_v07
 pid=d['recall'][d['recall_index']];paired=pid==d.get('paired_post');oldlen=len(d['recall']);idx=d['recall_index'];target=recall_v07.advance(d,remembered,reason)
 if paired and not remembered:
  d['paired_post']=None
  if len(d['recall'])>oldlen:
   reserved=set(d['recall'])|set(d['recall_seen']);reserved.discard(d['recall'][idx+1]);pool=[p for p in d['pair_candidates'] if p not in reserved]
   same=[p for p in pool if recall_v07.group(d['states'][p])==recall_v07.group(d['states'][pid])];pool=same or pool
   if pool:
    p=random.Random(d['seed']+'pair-replace'+str(idx)).choice(pool);d['recall'][idx+1]=p;d['recall_seen'][-1]=p;d['paired_post']=p
    d['sampling']['draws'][-1].update(post_id=p,reason='paired_replacement',candidates=pool,candidate_count=len(pool),probability=1/len(pool))
 return target

def prediction_input(d,pid,at):
 """Whitelist only: changing answers/outcomes/branches after at cannot change this result."""
 profile={k:a['value'] for k,a in d.get('answers',{}).get('pre',{}).items() if a.get('answered_at','~')<=at and not a.get('missing_reason')}
 snapshots=[x for x in d.get('exposure_snapshots',[]) if x['at']<=at]
 own=[x for x in snapshots if x['post_id']==pid]
 if not own:raise ValueError('prediction precedes target exposure')
 return dict(prediction_time=at,user_profile=profile,target=copy.deepcopy(own[-1]),history=copy.deepcopy(snapshots),prior_actions=copy.deepcopy([x for x in d.get('known_history',[]) if x['at']<=at and x['post_id']!=pid]))
