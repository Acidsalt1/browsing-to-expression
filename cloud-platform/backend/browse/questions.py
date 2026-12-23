"""V0.7 question schema. Codes are stored only; participant labels contain no codes."""
import copy
DOMAINS=['搞笑娱乐','学习科技','日常生活','社会话题']
MISSING={'skipped':'跳过','refused':'暂不回答','forgot':'现在记不清','unknown':'无法判断','not_thought':'当时没想过','not_applicable':'不适用'}
def q(id,text,options=None,kind='single',exclusive=None,max_choices=None):
    return dict(id=id,text=text,options=[dict(value=str(i),label=x) for i,x in enumerate(options or [])],kind=kind,exclusive=[str(i) for i in exclusive or []],max_choices=max_choices,missing={'skipped':'跳过','refused':'暂不回答'})
def scale(id,text,ends,recall=True):
    a=q(id,text,[ends[0],'', '','',ends[1]])
    for i,o in enumerate(a['options'],1):o.update(value=str(i),label=str(i)+(' '+o['label'] if o['label'] else ''))
    if recall:a['missing']={k:MISSING[k] for k in ['not_thought','forgot','not_applicable','refused','skipped']}
    return a
PRE=[q('P1','你的年龄在哪个范围？',['18–24岁','25–34岁','35–44岁','45–54岁','55–64岁','65岁及以上']),q('P2','你目前有哪些身份或工作状态？可多选。',['在校学习','受雇工作','自营或自由职业','正在求职','照料家庭','已退休','其他'],'multi'),q('P3','你的主要工作属于哪一类？如有多份工作，请按投入时间最长的一份选择。',['管理','专业或技术工作','行政或文职','销售或服务','生产或运输','农林牧渔','其他','目前没有工作']),q('P4','过去7天，你有几天在社交媒体上浏览过帖子？请填0至7之间的整数。',kind='integer'),q('P5','过去7天，你在各个社交媒体平台上合计大约发了多少条评论？',['0条','1–2条','3–5条','6–10条','11–20条','21条及以上','记不清']),q('P6','你平时对以下类型的社交媒体内容有多感兴趣？每行选一项。',kind='matrix'),scale('P7','此刻，你觉得自己的时间有多紧张？',['完全不紧张','非常紧张'],False)]
PRE[3].update(min=0,max=7);PRE[3]['missing']['forgot']='记不清'
PRE[5].update(rows=DOMAINS,options=[dict(value=str(i+1),label=x) for i,x in enumerate(['完全不感兴趣','不太感兴趣','一般','比较感兴趣','非常感兴趣'])])
H=[q('H1','你还能回想起第一次看到这条帖子时的感受吗？',['能清楚回想','能大致回想','只认得帖子，想不起当时的感受','不记得这条帖子']),q('H2','参加本次研究之前，你见过这条相同的帖子吗？',['没见过','见过但没评论','曾经评论过','见过，忘了是否评论','不确定'])]
CORE=[*H,scale('Q1','你对这条帖子讲的事情有多感兴趣？',['完全没兴趣','非常感兴趣']),scale('Q2','看到这条帖子之前，你对它提到的事情有多熟悉？',['完全不熟悉','非常熟悉']),scale('Q3','这件事和你自己的生活有多大关系？',['毫无关系','关系非常大']),q('Q4','你对这件事有自己的想法吗？',['没有','有些模糊','已有具体想法']),scale('Q5','如果要写评论，你有多大把握把意思说清楚？',['完全没把握','非常有把握']),scale('Q6','你觉得自己能给读评论的人补充多少有用信息？',['一点也不能','能补充很多']),scale('Q7','把自己的看法写出来，对你有多重要？',['完全不重要','非常重要']),scale('Q8','你有多担心别人看了你的评论后对你印象变差？',['完全不担心','非常担心']),scale('Q9','你有多担心自己会在评论中把事实说错？',['完全不担心','非常担心']),scale('Q10','如果写评论，把想法组织成句子有多费力？',['完全不费力','非常费力']),scale('Q11','接着看其他帖子对你有多大吸引力？',['毫无吸引力','非常有吸引力']),scale('Q12','当时，你有多想给这条帖子写评论？',['完全不想','非常想']),q('Q13','当时，你是否已经打算写评论？',['没考虑过','考虑后决定不写','还没决定','已打算写']),scale('Q14','你觉得自己的评论有多大可能影响别人对这件事的看法？',['完全不可能','非常有可能'])]
EMOTION=[scale('E1','刚看到这条帖子时，你的情绪有多强烈？',['没有明显情绪','非常强烈']),q('E2','你当时有哪些感受？可多选。',['开心','兴奋','感动','惊讶','同情','难过','担忧','生气','反感','尴尬','其他','说不清'],'multi',[11]),scale('E3','当时，你有多想通过写评论把这些感受表达出来？',['完全不想','非常想'])]
DISCUSSION=[q('T1','第一次浏览时，在开始输入前，你读过这条帖子下其他参与者写的评论吗？先不算返回后读到的评论。',['读过至少一条','看到有评论，但没读内容','看到评论区是空的','没留意评论区','评论区没能加载出来','记不清']),scale('T2','你想说的内容，有多少已被别人说过？',['完全没有','全部说过了']),scale('T3','在这里说出自己的看法，你觉得有多自在？',['很不自在','非常自在']),scale('T4','你读到的评论中，有多少和你的看法一致？',['一条也没有','全部一致']),scale('T5','从这些评论看，你觉得这里的人有多愿意听不同意见？',['完全不愿意','非常愿意'])]
for x in DISCUSSION[1:]:x['missing']={k:MISSING[k] for k in ['unknown','skipped','refused']}
DISCUSSION[1]['options'].append(dict(value='no_content',label='当时没有想说的内容'));DISCUSSION[3]['options'].append(dict(value='no_view',label='自己还没形成看法'))
def motives(id,text,labels,exclusive):return q(id,text+' 最多选3项。',labels,'multi',exclusive,3)
WHY_C=motives('A1','回想第一次成功发出评论前，哪些原因促使你写下这条评论？',['说出自己的看法','分享亲身经历','补充有用的信息','提出不同的角度','纠正我认为有误的信息','反驳某个观点','支持某个人','提供帮助或建议','提问或求证','希望有人回应我','表达当时的情绪','和别人聊几句','其他','没有特别的原因','记不清','暂不回答'],[13,14,15])
WHY_N=motives('B1','这次没有发出评论，哪些情况符合你的经历？',['我对这件事没兴趣','光是看看就够了','没有想到要写什么','还想多了解一些情况','想说的话已被别人说过','觉得写了也起不了什么作用','担心把事实说错','担心别人对我印象不好','不想卷入争论','不想透露自己的情况','组织语言太费力','用设备输入文字不方便','时间不够','想接着看别的帖子','我平时就很少评论','临时有别的事打断了我','点赞已经表达了我的意思','遇到了页面或提交故障','其他','没有特别的原因','记不清','暂不回答'],[19,20,21])
D=motives('D1','第一次发出评论前，哪些情况影响了你后来发表评论的决定？',['读到了其他人的评论','发现有人和我的观点不同','获得了新信息','想法逐渐清晰','想起了自己的经历','情绪发生了变化','后来有了更多时间','没有特别的变化','其他','记不清'],[7,9])
B0=q('B0','从第一次看到这条帖子到浏览结束，你有没有在某个时候打算写评论？',['没考虑过','考虑过，但一直没打算写','曾经打算写','记不清'])
G=[q('G1','回想整个过程，下面哪一项最接近实际情况？',['打算写，但没开始输入','输入过，没有点提交','点了提交，没能发出去','我记得已经发出','不记得有过上述情况','记不清']),q('G2','后来没发出评论，你觉得最关键的原因是什么？',['改变了想法','读到其他评论后觉得不用再写','担心发出去的后果','没能把意思写清楚','被打断','时间不够','想晚点再写','操作或提交失败','其他','没有特别的原因','记不清'])]
LIKE=[motives('L1','你第一次给这条帖子点赞是出于哪些原因？',['内容有趣','认同观点','内容有用','支持或鼓励发帖人','引起情绪共鸣','希望以后能找到','希望看到更多类似内容','不想写评论，用点赞表达态度','习惯性点赞','不小心点到','其他','记不清'],[9,11])]
SHARE=[scale('S0','如果在平时使用的社交媒体上看到这条帖子，你会考虑分享给别人吗？',['完全不会','非常可能']),motives('S1','你为什么会考虑分享这条帖子？',['有趣，想和别人一起看','对别人有帮助','希望别人了解这件事','想和熟人讨论','表达自己的态度','提醒他人','某个特定的人会感兴趣','方便以后查看','其他','记不清'],[9])]
OPEN=q('O1','回想浏览这条帖子的整个过程，什么最影响你最后的做法？选填。可以写“没有特别的原因”。',kind='text')
END=[]
CONFLICT=dict(value='memory_conflict',label='与我的记忆不符')
ALL=PRE+CORE+EMOTION+DISCUSSION+[OPEN,WHY_C,WHY_N,D,B0]+G+LIKE+SHARE
for x in [WHY_C,WHY_N,B0,D,*G,*LIKE,*SHARE]:
    x['options'].append(copy.deepcopy(CONFLICT))
    if x['kind']=='multi':x['exclusive'].append('memory_conflict')
def recall_questions(state,extra,answers):
    def v(k):
        a=answers.get(k,{})
        return None if a.get('missing_reason') else a.get('value')
    if state.get('recall_conflict'):return []
    if v('H1') not in ('0','1'):return copy.deepcopy(H[:1])
    items=copy.deepcopy(CORE+[EMOTION[0]])
    if v('E1') in ('2','3','4','5'):items+=copy.deepcopy(EMOTION[1:])
    items+=copy.deepcopy(DISCUSSION[:1])
    if v('T1')=='0':items+=copy.deepcopy(DISCUSSION[1:])
    items.append(copy.deepcopy(OPEN))
    if state.get('commented'):
        items.append(copy.deepcopy(WHY_C))
        if state.get('returned_before_comment') or v('Q12') in ('1','2') or v('Q13') in ('0','1'):items.append(copy.deepcopy(D))
    else:
        items+=copy.deepcopy([B0,WHY_N])
        if v('Q13')=='3' or v('B0')=='2' or state.get('input_started') or state.get('submit_failed'):
            items.append(copy.deepcopy(G[0]))
            if v('G1') in ('0','1','2'):items.append(copy.deepcopy(G[1]))
    if state.get('ever_liked'):items+=copy.deepcopy(LIKE)
    if state.get('verifiable_share'):
        if state.get('share_success'):
            x=copy.deepcopy(SHARE[1]);x['text']='你当时为什么分享这条帖子？最多选3项。';items.append(x)
    else:
        items.append(copy.deepcopy(SHARE[0]))
        if v('S0') in ('4','5'):items.append(copy.deepcopy(SHARE[1]))
    result=[]
    for item in items:
        result.append(item)
        if item['id'] in ('A1','B1'):
            chosen=v(item['id']);sub=[o for o in item['options'] if isinstance(chosen,list) and o['value'] in chosen and o['value'] not in item['exclusive']]
            if len(sub)>1:
                main=q('A2' if item['id']=='A1' else 'B2','其中哪一项影响最大？')
                main['options']=sub+[dict(value='indistinguishable',label='分不出主次'),copy.deepcopy(CONFLICT)];result.append(main)
    return result

for item in ALL:
    labels={'P7':['完全不紧张','不太紧张','一般','比较紧张','非常紧张'],'E1':['没有明显情绪','较弱','中等','较强','非常强烈'],'E3':['完全不想','不太想','一般','比较想','非常想'],'S0':['完全不会','不太会','不确定','比较可能','非常可能']}.get(item['id'])
    if labels:
        for i,label in enumerate(labels):item['options'][i]['label']=str(i+1)+' '+label
    if item['id']=='Q8':item['help']='没想到别人会看评论时，可以选“当时没想过”。想到了读者但没有顾虑时，选“完全不担心”。'
