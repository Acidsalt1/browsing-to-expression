"""V0.9问卷；前测采用独立题号，避免改写旧题的含义。"""
import copy
from . import v08
from . import questions_v07 as old
q,scale=old.q,old.scale
PRE=[]
def add(id,text,opts=None,section=None,kind='single',exclusive=None,max_choices=None):
 x=q('V09_'+id,text,opts,kind,exclusive,max_choices)
 if section:x['section']=section
 PRE.append(x);return x
add('age','你的年龄在哪个范围？',['18–24岁','25–34岁','35–44岁','45–54岁','55–64岁','65岁及以上'],'基本信息与日常使用')
x=add('gender','你的性别是？',['男','女','其他']);x['missing']={'skipped':'跳过','refused':'暂不回答'}
add('education','你目前的最高受教育程度（含在读）是？',['初中及以下','高中或中专','大专','本科','硕士研究生','博士研究生','其他'])
add('status','你目前的主要身份或工作状态是？如有多项，请选最符合的一项。',['在校学习','受雇工作','自营或自由职业','正在求职','照料家庭','已退休','其他'])
add('occupation','你的主要工作属于哪一类？如有多份工作，请按投入时间最长的一份选择。',['管理','专业或技术工作','行政或文职','销售或服务','生产或运输','农林牧渔','其他','目前没有工作'])
add('duration','过去7天，你平均每天使用社交媒体多长时间？',['未使用','不足30分钟','30分钟至不足1小时','1至不足2小时','2至不足4小时','4小时及以上','记不清'],'平时使用社交媒体的情况')
add('platforms','过去7天，你最常使用哪些平台？最多选3项。',['微信','微博','小红书','抖音','快手','哔哩哔哩','知乎','豆瓣','其他','未使用'],kind='multi',exclusive=[9],max_choices=3)
add('purposes','你平时使用社交媒体的主要目的是什么？最多选3项。',['获取新闻或资讯','学习知识或技能','娱乐放松','消磨时间','获取生活或消费建议','与人交流','分享生活或观点','了解他人看法','其他'],kind='multi',max_choices=3)
add('read_comments','平时浏览的帖子中，你会在多大比例的帖子下阅读评论？',['几乎没有','少部分','大约一半','大部分','几乎每一条','说不清'])
for i,text in enumerate(['给帖子点赞','分享或转发帖子','直接在帖子下留言','回复其他人的评论','主动发布帖子','输入评论后没有发出'],1):
 x=add('behavior_'+str(i),'过去30天，你大约做过多少次下列事情？——'+text,['0次','1–2次','3–5次','6–10次','11–30次','31次及以上','记不清'],'过去30天的互动' if i==1 else None)
 x['help']='同一条评论只归到一行。直接在帖子下留言算发表评论，针对其他评论留言算回复。输入后没有发出指已经写了文字，最终没有成功发出。'
texts=['对帖子里的事情有自己的看法时，我通常愿意主动写评论。','写评论时，我有把握用文字把自己的意思说清楚。','如果我知道的信息能帮到别人，我愿意在评论里分享。','如果我认为帖子中有事实错误，我愿意在评论中指出来。','对我来说，把想法组织成一条评论很费力。','想到别人会读我的评论时，我会担心他们对我有不好的看法。','看到评论区里有人争吵时，我倾向于避开这场讨论。','当我的看法和我读到的大多数评论不同时，我仍愿意说出自己的看法。','如果别人已经说出了我想说的内容，我通常就不再重复评论。','当我有话想说、帖子下还没有评论时，我愿意第一个发表评论。']
for i,text in enumerate(texts,1):
 x=scale('V09_trait_'+str(i),text,['完全不符合','非常符合'],False)
 for o,label in zip(x['options'],['完全不符合','不太符合','一般','比较符合','非常符合']):o['label']=o['value']+' '+label
 x['missing'].update(not_encountered='没遇到',forgot='记不清');x['help']='请按过去30天的通常情况作答。即使没发过评论，也可以根据当时的想法回答；没遇到或记不清时不用猜。'
 if i in (1,6):x['section']='写评论时的感受' if i==1 else '评论区与内容偏好'
 PRE.append(x)
x=copy.deepcopy(old.PRE[5]);x['id']='V09_interests';x['section']='平时关注的内容';PRE.append(x)
x=copy.deepcopy(old.PRE[6]);x['id']='V09_time_pressure';PRE.append(x)
PAIR=copy.deepcopy(v08.PAIR);PAIR['text']='请回想刚才看到这条帖子、屏幕上出现简短提问的那一刻。当时，你有多想给这条帖子写评论？';PAIR['missing']['forgot']='记不清那一刻';PAIR['help']='请按现在能回想起来的感受作答，不用猜自己之前选了什么。'
ALL=PRE+copy.deepcopy(old.ALL[len(old.PRE):])+[PAIR]
def pre_items(d):return copy.deepcopy(PRE)
def recall(d,pid,answers):
 items=old.recall_questions(d['states'][pid],False,answers)
 answered=any(s.get('post_id')==pid and s.get('shown') and not s.get('answers',{}).get('M1',{}).get('missing_reason') and s.get('answers',{}).get('M1',{}).get('value') in ('1','2','3','4','5') for s in d.get('micro',{}).get('slots',[]))
 if answered and any(x['id']=='H2' for x in items):
  items=[x for x in items if x['id']!='Q12'];items.insert(1,copy.deepcopy(PAIR))
 return items
