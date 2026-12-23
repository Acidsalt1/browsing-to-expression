"""V0.6共同题、原因题与深问路由。题号按原文保存。"""
from copy import deepcopy
DOMAINS=['工作与职业发展','日常消费与服务','交通出行','数字产品与网络生活']
MISSING=dict(skipped='暂不回答',forgot='现在记不清',not_considered='当时没想过',not_applicable='不适用',unknown='无法判断',no_content='当时没有想说的内容',no_position='自己还没形成看法')
def q(id,text,options=(),kind='single',**kw):
 return dict(id=id,text=text,kind=kind,options=[dict(value=str(i),label=x) for i,x in enumerate(options)],exclusive=[],missing={'skipped':'暂不回答'},**kw)
def sc(id,text,left,right):
 x=q(id,text);x['options']=[dict(value=str(i),label=str(i)+' '+(left if i==1 else right if i==5 else '')) for i in range(1,6)];x['missing']={k:MISSING[k] for k in ('not_considered','forgot','not_applicable','skipped')};return x
def multi(id,text,opts,exclusive=(),limit=None):
 x=q(id,text,opts,'multi');x['exclusive']=[str(i) for i in exclusive]
 if limit:x['max_choices']=limit
 return x
PRE=[q('P1','你的年龄在哪个范围？',['18–24岁','25–34岁','35–44岁','45–54岁','55–64岁','65岁及以上']),multi('P2','你目前有哪些身份或工作状态？可多选。',['在校学习','受雇工作','自营或自由职业','正在求职','照料家庭','已退休','其他']),q('P2a','你目前的主要工作属于哪一类？如有多份工作，请按投入时间最长的一份选择。',['管理','专业或技术工作','行政或文职','销售或服务','生产或运输','农林牧渔','其他','目前没有工作']),q('P3','过去7天，你有几天在社交媒体上浏览过帖子？',kind='number',min=0,max=7),q('P4','过去7天，你在各个社交媒体平台上合计大约发了多少条评论？',['0条','1–2条','3–5条','6–10条','11–20条','21条及以上'])]
for x in PRE:
 if x['id'] in ('P3','P4'):x['missing']['forgot']='记不清'
for prefix,text,left,right in [('P5','兴趣程度','完全不感兴趣','非常感兴趣'),('P6','熟悉程度','完全不熟悉','非常熟悉')]:
 for i,d in enumerate(DOMAINS):
  x=sc(prefix+'_'+str(i),d+'：'+text,left,right);x.update(domain_id=['work','consumption','transport','digital'][i],domain_name=d);x['missing']={'skipped':'暂不回答'};PRE.append(x)
PRE += [sc('P7','此刻，你觉得自己的时间有多紧张？','完全不紧张','非常紧张'),q('C3','如果你在这里成功提交一条评论，除你和研究人员外，还有谁能看到？',['没有其他人','只有已在该帖下评论的人','本轮所有参与者','互联网上的所有人','不确定'])]
H=q('H1','你还能回想起第一次看到这条帖子时的感受吗？',['能清楚回想','能大致回想','只认得帖子，想不起当时的感受','不记得这条帖子'])
COMMON=[H,q('H2','参加本次研究之前，你见过这条相同的帖子吗？',['没见过','见过但没评论','曾经评论过','见过，忘了是否评论','不确定'])]
for id,text,left,right in [('Q1','你对这条帖子讲的事情有多感兴趣？','完全没兴趣','非常感兴趣'),('Q2','这件事和你自己的生活有多大关系？','毫无关系','关系非常大'),('Q4','如果要写评论，你有多大把握把意思说清楚？','完全没把握','非常有把握'),('Q5','你觉得自己能给读评论的人补充多少有用信息？','一点也不能','能补充很多'),('Q6','把自己的看法写出来，对你有多重要？','完全不重要','非常重要'),('Q7','你有多担心别人看了你的评论后对你印象变差？','完全不担心','非常担心'),('Q8','如果写评论，把想法组织成句子有多费力？','完全不费力','非常费力'),('Q9','接着看其他帖子对你有多大吸引力？','毫无吸引力','非常有吸引力'),('Q10','当时，你有多想给这条帖子写评论？','完全不想','非常想'),('Q12','你觉得自己的评论有多大可能影响别人对这件事的看法？','完全不可能','非常有可能')]:COMMON.append(sc(id,text,left,right))
COMMON.insert(4,q('Q3','当时，你对这件事有自己的想法吗？',['没有','有些模糊','已有具体想法']))
COMMON.insert(-1,q('Q11','当时，你是否已经打算写评论？',['没考虑过','考虑后决定不写','还没决定','已打算写']))
EMOTION=[sc('E1','当时，这条帖子让你产生的情绪有多强烈？','没有明显情绪','非常强烈'),multi('E2','你当时有哪些感受？可以多选。',['开心','兴奋','感动','惊讶','同情','难过','担忧','生气','反感','尴尬','其他','说不清'],[11]),sc('E3','当时，你有多想通过写评论把这些感受表达出来？','完全不想','非常想')]
T=[q('T1','第一次浏览且尚未开始输入时，你读过这条帖子下其他参与者写的评论吗？',['读过至少一条','看到有评论，但没读内容','看到评论区是空的','没留意评论区','评论区没能加载出来','记不清'])]
for id,text,left,right in [('T2','你想说的内容，有多少已经被别人说过了？','完全没有','全部说过了'),('T3','在这里说出自己的看法，你觉得有多自在？','很不自在','非常自在'),('T4','你读到的评论中，有多少和你的看法一致？','一条也没有','全部一致'),('T5','从这些评论看，你觉得这里的人有多愿意听不同意见？','完全不愿意','非常愿意')]:
 x=sc(id,text,left,right);x['missing']['unknown']='无法判断'
 if id=='T2':x['missing']['no_content']=MISSING['no_content']
 if id=='T4':x['missing']['no_position']=MISSING['no_position']
 T.append(x)
O=q('O1','回想这条帖子的整个浏览过程，什么最影响你最后的做法？选填。可以写“没有特别的原因”。',kind='text')
MATCH=q('MATCH','记录显示你在这条帖子下{result}。与你的记忆相符吗？',['相符','与我的记忆不符'])
A=multi('A1','回想第一次发出评论前，哪些原因促使你写下这条评论？最多选3项。',['说出自己的看法','分享亲身经历','补充有用的信息','提出不同的角度','纠正我认为有误的信息','反驳某个观点','支持某个人','提供帮助或建议','提问或求证','希望有人回应我','表达当时的情绪','和别人聊几句','其他','没有特别的原因','记不清'],[13,14],3)
B0=q('B0','从第一次看到这条帖子到浏览结束，你有没有在某个时候打算写评论？',['没考虑过','考虑过，但一直没打算写','曾经打算写','记不清'])
B=multi('B1','这次没有发出评论，哪些情况符合你的经历？最多选3项。',['我对这件事没兴趣','光是看看就够了','没有想到要写什么','还想多了解一些情况','想说的话已被别人说过','觉得写了也起不了什么作用','担心把事实说错','担心别人对我印象不好','不想卷入争论','不想透露自己的情况','组织语言太费力','用设备输入文字不方便','时间不够','想接着看别的帖子','我平时就很少评论','临时有别的事打断了我','点赞已经表达了我的意思','遇到了页面或提交故障','其他','没有特别的原因','记不清'],[19,20],3)
D=[q('D0','你还能回想起后来那一刻的感受吗？已评论者回想首次成功提交前；未评论者回想最后离开前。',['能清楚回想','能大致回想','分不清前后两个时刻','记不清']),sc('D1','当时，你有多想给这条帖子写评论？','完全不想','非常想'),sc('D2','当时，你有多担心别人看了你的评论后对你印象变差？','完全不担心','非常担心'),sc('D3','当时，这条帖子让你产生的情绪有多强烈？','没有明显情绪','非常强烈'),multi('D4','在这两个时刻之间，你读到了哪些评论？可多选。',['和我看法相近的','和我看法不同的','提供新信息的','其他评论','没有读到评论','记不清'],[4,5]),q('D4a','如果中途返回过这条帖子，你返回后读到过之前没读过的评论吗？',['读到过','只重读了之前的评论','返回后没读','不记得返回过','记不清']),multi('D5','在这两个时刻之间，还有哪些变化？可多选。',['了解了新的事实','想法更明确了','改变了原先的看法','想到了亲身经历','更有时间了','时间变少了','其他','没有别的变化','记不清'],[7,8]),q('D6','以上经历中，有没有哪一件让你更想写或更不想写？选填。',kind='text')]
G=[q('G1','回想整个过程，下面哪一项最接近实际情况？',['打算写，但没开始输入','输入过，没有点提交','点了提交，没能发出去','我记得已经发出','不记得有过上述情况','记不清']),q('G2','后来没发出评论，你觉得最关键的原因是什么？',['改变了想法','读到其他评论后觉得不用再写','担心发出去的后果','没能把意思写清楚','被打断','时间不够','想晚点再写','操作或提交失败','其他','没有特别的原因','记不清'])]
X=[sc('X1','在看到这条帖子之前，你对它提到的具体事情有多熟悉？','完全不熟悉','非常熟悉'),sc('X2','光是阅读，在多大程度上已经满足了你当时的需要？','完全没满足','完全满足'),sc('X3','你有多担心自己会在评论中把事实说错？','完全不担心','非常担心'),sc('X4','用当时的设备把文字输入进去，对你来说有多费力？','完全不费力','非常费力'),sc('X5','总的来说，你觉得给这条帖子写评论有多值得？','完全不值得','非常值得')]
R=[sc('R1','假如你写下评论，当时你觉得其他参与者对你印象变差的可能性有多大？','完全不可能','非常可能'),sc('R2','假如真有人因此对你印象变差，你觉得自己会有多困扰？','完全不困扰','非常困扰')]
L=[q('L1','第一次点赞时，你主要想做什么？即使后来取消，也请回想当时。',['认同内容','支持发帖人','标记看过','方便以后找到','顺手点了','误触','其他','记不清']),q('L2','那次点赞之后，你想给这条帖子写评论的程度有变化吗？',['比之前更想写','和之前一样','比之前更不想写','当时没考虑过评论','这之前已经评论过','记不清'])]
ALL=PRE+COMMON+EMOTION+T+[O,MATCH,A,B0,B]+D+G+X+R+L

def val(a,k):
 x=a.get(k,{})
 return None if x.get('missing_reason') else x.get('value')
def remembered(a):return val(a,'H1') in ('0','1')
def conflict(a):return val(a,'MATCH')=='1' or val(a,'G1')=='3'
def eligibility(s,a):
 g=not s.get('commented') and (val(a,'Q11')=='3' or val(a,'B0')=='2' or s.get('input_started') or s.get('submit_failed'))
 d=bool(s.get('revisit_before_reference')) or g or (s.get('commented') and (val(a,'Q10') in ('1','2') or val(a,'Q11') in ('0','1')))
 return d,g

def items(stage,s,a):
 if stage=='pre':return deepcopy(PRE)
 if stage=='recall':
  out=[H]
  if remembered(a):
   out=COMMON+EMOTION[:1]
   if val(a,'E1') in ('2','3','4','5'):out+=EMOTION[1:]
   out+=T[:1]
   if val(a,'T1')=='0':out+=T[1:]
   out+=[O]
 elif stage=='reasons':
  m=deepcopy(MATCH);m['text']=m['text'].format(result='发出了评论' if s.get('commented') else '没有发出评论');out=[m]
  if not conflict(a):
   reason=A if s.get('commented') else B;out+=([reason] if s.get('commented') else [B0,reason])
   selected=val(a,reason['id']);opts=[x for x in reason['options'] if isinstance(selected,list) and x['value'] in selected and x['value'] not in reason['exclusive']]
   if len(opts)>1:
    main=q('A2' if s.get('commented') else 'B2','影响最大的一项是？');main['options']=opts+[dict(value='equal',label='分不出主次')];out+=[main]
 elif stage=='deep':
  out=[];d,g=eligibility(s,a)
  if conflict(a):return deepcopy(G[:1])
  if d:
   out+=D[:1]
   if val(a,'D0') in ('0','1'):
    out+=D[1:5]
    if s.get('revisit_before_reference') and isinstance(val(a,'D4'),list) and any(v in val(a,'D4') for v in ('0','1','2','3')):out+=D[5:6]
    out+=D[6:]
  if g:
   out+=G[:1]
   if val(a,'G1') in ('0','1','2'):out+=G[1:]
  out+=X
  if val(a,'Q7') in ('1','2','3','4','5'):out+=R
  if s.get('ever_liked'):out+=L
 else:out=[]
 return deepcopy(out)
