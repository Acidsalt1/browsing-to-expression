"""浏览与表达 V0.2；稳定题号、选项代码与独立缺失编码。"""
DOMAINS = ['搞笑娱乐', '学习科技', '日常生活', '社会话题']
MISSING = {'skipped': '跳过', 'unknown': '无法判断', 'forgot': '记不清', 'refused': '不愿回答', 'not_noticed':'没注意到'}


def q(id, text, options=None, kind='single', exclusive=None):
    return dict(id=id, text=text, options=[{'value': str(i), 'label': x} for i, x in enumerate(options or [])],
                kind=kind, exclusive=[str(i) for i in (exclusive or [])], missing=MISSING)


def scale(id, text, labels):
    x = q(id, text, labels)
    for i, option in enumerate(x['options'], 1):
        option['value'] = str(i)
        option['label'] = str(i)+' '+option['label']
    return x


PRE = [q('PRE01', '平时你喜欢浏览哪些类型的内容？可多选。', DOMAINS + ['没有明显偏好', '其他'], 'multi', [4]),
       *[scale('PRE02_' + str(i), '在今天之前，你对“' + d + '”通常有多熟悉？', ['完全不熟悉','不太熟悉','一般','比较熟悉','非常熟悉']) for i,d in enumerate(DOMAINS)],
       q('PRE03','过去7天，你在网络帖子或视频下主动提交过多少条评论或回复？',['0条','1—2条','3—5条','6—10条','11条及以上']),
       q('PRE04','现在完成这次浏览任务时，你是否赶时间？',['完全不赶时间','不太赶时间','一般','比较赶时间','非常赶时间'])]
CORE = [q('POST00','刚才自由浏览时，你对这条帖子的接触情况最接近哪一种？',['没注意到这条帖子','只看了标题或图片','大致浏览了内容','看了大部分内容','基本看完了内容']),
        q('POST00B','在今天这次实验之前，你是否见过相同或基本相同的内容？',['没见过','见过，但没评论过','见过，也评论或回复过']),
        scale('POST01','刚才，这条帖子对你有多大吸引力？',['完全没有吸引力','吸引力较小','一般','比较有吸引力','非常有吸引力']),
        scale('POST02','在今天看到这条帖子之前，你对它涉及的具体话题有多熟悉？',['完全不熟悉','不太熟悉','一般','比较熟悉','非常熟悉']),
        q('POST03','刚才浏览时，你是否想到了可以在这里说的具体内容？',['没有想到','想到了一点，但不具体','想到了具体内容']),
        scale('POST04','刚才，你觉得在这里说出自己的看法有多值得？',['完全不值得','不太值得','一般','比较值得','非常值得']),
        scale('POST05','刚才，你有多担心自己评论得不准确或不合适？',['完全不担心','不太担心','一般','比较担心','非常担心']),
        scale('POST06','刚才，你有多担心评论后受到负面评价或引起争论？',['完全不担心','不太担心','一般','比较担心','非常担心'])]
DISCUSSION = [q('POST07','刚才查看讨论时，你想说的内容有多少已经有人说过？',['我没想到具体内容','基本没有','有一部分','大部分或全部']),
              scale('POST08','刚才看到的讨论氛围，让你觉得加入讨论有多自在？',['完全不自在','不太自在','一般','比较自在','非常自在'])]
WHY_C = q('WHY_C','刚才你发表评论，主要出于哪些原因？可多选。',['想问一个问题','想纠正或补充信息','想分享自己的经历','想表达自己的看法或感受','想回应某条评论','想支持、安慰或帮助别人','想开个玩笑或一起互动','因为觉得任务希望我评论','其他'],'multi')
WHY_N = q('WHY_N','刚才你没有发表评论，主要出于哪些原因？可多选。',['看看就足够了','对这条内容兴趣不大','没想到要说什么','不够了解这个话题','想说的已有其他人说过','觉得说出来没什么意义','担心说错或不合适','担心负面评价或争论','当时没空或觉得输入麻烦','没注意到评论入口','写了但没有提交','遇到技术问题','其他'],'multi')
LIKE = [q('LIKE01','刚才浏览时，你曾为这条帖子点过赞，主要出于哪些原因？可多选。',['觉得内容有趣或喜欢它','认同其中的观点','觉得有用或有收获','想支持或鼓励发布者','想表达自己看过或参与了','顺手点了，没有特别考虑','误触，并非有意点赞','因为觉得任务希望我互动','其他'],'multi'),
        q('LIKE02','刚才你后来取消了点赞，最主要是为什么？',['一开始误触了','后来改变了看法','不想保留点赞','其他'])]
SHARE = [scale('SHARE01','如果在你平时使用的平台上看到这条帖子，你有多大可能分享给别人？',['完全不会','可能性较低','一般','比较可能','非常可能']),
         q('SHARE02','如果你分享这条帖子，可能主要是为什么？可多选。',['觉得某个人会需要这些信息','想一起讨论或听听别人怎么看','想分享有趣的内容','想表达自己的观点或态度','想提醒别人注意这件事','想支持发布者或相关的人','其他','还没想好'],'multi',[7]),
         q('SHARE03','如果分享，你可能会采用哪些方式？可多选。',['私发给某个人','发到群聊','公开转发或分享到个人主页','其他','还没想好'],'multi',[4])]
END = [scale('END01','刚才的浏览方式，与你平时刷帖子有多相似？',['完全不像','不太像','一般','比较像','非常像']),
       scale('END02','实验过程中，你在多大程度上觉得自己应该点赞或发表评论来完成任务？',['完全没有','程度较小','一般','程度较大','程度很大']),
       q('END03','过程中是否遇到影响浏览或评论的问题？可多选。',['没有','加载慢或卡顿','找不到评论入口','输入或提交异常','意外刷新／断开','内容显示不全','其他'],'multi',[0]),
       q('END04','有没有哪道问题不好理解，或哪种重要原因没有列出来？',kind='text'),
       q('END05','你觉得这项研究主要想了解什么？',kind='text')]

# 按题目保留适用的非实质作答选项；缺失类别与数值答案分开。
for item in PRE+CORE+DISCUSSION+[WHY_C,WHY_N]+LIKE+SHARE+END:
    id=item['id']
    keys=['skipped','forgot','refused']
    if id.startswith('PRE02_') or id=='PRE04':
        keys=['skipped','unknown','refused']
    elif id in ('POST01','POST02','POST04','POST05','POST06'):
        keys=['skipped','unknown','forgot','refused']
    elif id=='POST07':
        keys=['skipped','not_noticed','forgot','refused']
    elif id=='POST08':
        keys=['skipped','not_noticed','unknown','forgot','refused']
    elif id in ('SHARE01','END01','END02'):
        keys=['skipped','unknown','refused']
    elif id in ('PRE01','SHARE02','SHARE03','END03'):
        keys=['skipped','refused']
    elif id in ('END04','END05'):
        keys=['skipped']
    item['missing']={k:MISSING[k] for k in keys}
    if id.startswith('PRE02_') or id=='PRE04':
        item['missing']['unknown']='不确定'


def recall_questions(state, extra, answers):
    import copy
    items = copy.deepcopy(CORE[:1])
    exposure = answers.get('POST00', {})
    if exposure.get('missing_reason') or exposure.get('value') in (None, '0'):
        return items
    items += copy.deepcopy(CORE[1:])
    if state.get('discussion_opened'):
        items += copy.deepcopy(DISCUSSION)
    reason = copy.deepcopy(WHY_C if state.get('commented') else WHY_N)
    if not state.get('commented') and state.get('liked'):
        reason['text'] = '刚才你点赞了，但没有发表评论，主要是为什么？'
    items.append(reason)
    if extra:
        if state.get('ever_liked'):
            items.append(copy.deepcopy(LIKE[0]))
            if state.get('like_cancelled') and not state.get('liked'):
                items.append(copy.deepcopy(LIKE[1]))
        items.append(copy.deepcopy(SHARE[0]))
        if answers.get('SHARE01', {}).get('value') in ('2','3','4','5'):
            items += copy.deepcopy(SHARE[1:])
    result = []
    for item in items:
        result.append(item)
        if item['id'] in ('WHY_C','WHY_N','LIKE01','SHARE02'):
            selected = answers.get(item['id'], {}).get('value', [])
            substantive = [o for o in item['options'] if isinstance(selected,list) and o['value'] in selected and o['value'] not in item['exclusive']]
            if len(substantive) > 1:
                main = q({'WHY_C':'WHY_MAIN','WHY_N':'WHY_MAIN','LIKE01':'LIKE_MAIN','SHARE02':'SHARE_MAIN'}[item['id']], '其中最主要的原因是哪一个？')
                main['options'] = substantive + [{'value':'indistinguishable','label':'难以区分'}]
                result.append(main)
    return result
