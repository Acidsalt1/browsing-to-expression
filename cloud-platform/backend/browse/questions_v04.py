"""浏览表达 V0.4，题号与2026-12-15文档一致。"""
from .questions import DOMAINS
MISSING = dict(skipped='暂不回答', forgot='不记得', not_applicable='不适用', refused='不愿回答', no_reader='没有想到读者')
DOMAIN_IDS = ['entertainment', 'science_learning', 'daily_life', 'social_topics']

def q(id, text, options=(), kind='single', missing=('skipped',), **kwargs):
    return dict(id='V04_'+id, text=text, kind=kind, options=[dict(value=str(i),label=s) for i,s in enumerate(options)], exclusive=[], missing={k:MISSING[k] for k in missing}, **kwargs)

def scale(id,text,left,right,missing=('skipped',)):
    item=q(id,text,missing=missing)
    item['options']=[dict(value=str(i),label=f'{i} '+(left if i==1 else right if i==5 else '')) for i in range(1,6)]
    return item

PRE=[]
for prefix,text,left,right in [('PRE01','你对下列主题感兴趣吗？','完全不感兴趣','非常感兴趣'),('PRE02','你对下列主题熟悉吗？','完全不熟悉','非常熟悉')]:
    for domain_id,name in zip(DOMAIN_IDS,DOMAINS):
        item=scale(prefix+'_'+domain_id,text+'（'+name+'）',left,right)
        item.update(domain_id=domain_id,domain_name=name)
        PRE.append(item)
PRE += [q('PRE03','过去7天，你大约在社交媒体发布过多少条评论？',['0','1—2','3—5','6—10','11及以上'],missing=('forgot','skipped')),scale('PRE04','你现在感觉时间紧张吗？','完全不紧张','非常紧张')]
CHECK=[q('CHK01','你还记得刚才看过这条帖子吗？',['记得','不太确定','不记得']),q('CHK02','在参加本次研究之前，你是否见过或评论过相同内容？',['没见过','见过但未评论','曾评论过','不确定'])]
CORE=CHECK+[
    scale('Z01','这条内容当时有多吸引你继续看？','完全不吸引','非常吸引'),
    scale('Z02','当时你对这个具体话题有多熟悉？','完全不熟悉','非常熟悉'),
    q('Z03','当时你是否已经形成可以写出的评论内容？',['没有想法','有些模糊想法','已有具体内容'],missing=('forgot','skipped')),
    scale('Z04','假如当时决定写评论，你有多大把握把意思说清楚？','完全没把握','非常有把握')]
for id,text,left,right in [
    ('B01','当时你觉得，自己的评论能够给这条内容补充有用信息或新的角度吗？','完全不能','非常能'),
    ('B02','当时你觉得，写一条评论能够满足自己表达看法的需要吗？','完全不能','非常能'),
    ('S01','当时你觉得，继续看其他内容比停下来写评论更值得吗？','完全不觉得','非常觉得'),
    ('R01','当时你有多担心自己的评论在事实或理解上出错？','完全不担心','非常担心'),
    ('R02','按照平台实际的可见规则，当时你有多担心评论会让读者对你产生负面评价？（本平台读者为研究团队）','完全不担心','非常担心'),
    ('K01','当时如果要写评论，组织想法对你来说有多费力？','完全不费力','非常费力'),
    ('K02','当时如果要写评论，打字和完成提交对你来说有多费力？','完全不费力','非常费力')]:
    CORE.append(scale(id,text,left,right,('forgot','not_applicable','skipped')+(('no_reader',) if id=='R02' else ())))
DISCUSSION=[scale('CTX01','你当时觉得，想说的话是否已经被现有评论说过了？','完全没有','几乎都说过了',('not_applicable','forgot','skipped')),scale('CTX02','你当时觉得这个评论区的交流氛围是否适合自己参与？','完全不适合','非常适合',('not_applicable','forgot','skipped'))]
DETAIL=[scale('RP01','当时如果你评论，你认为读者作出负面评价的可能性有多大？','非常小','非常大',('no_reader','forgot','skipped')),scale('RI01','如果出现这样的负面评价，你觉得会对自己造成多大困扰？','几乎没有','非常大',('not_applicable','forgot','skipped')),scale('D01','在那个时候，你有多想为这条帖子写评论？','完全不想','非常想'),q('D02','当时你是否认真打算写评论？',['没有','曾考虑但没打算','有打算'],missing=('forgot','skipped')),scale('D03','总体而言，当时你觉得停下来写评论值得吗？','完全不值得','非常值得')]
WHY_C=q('WHY_C','回想第一次提交评论之前，哪些原因促使你评论？最多选3项，可补充。',['补充信息','表达看法','纠正错误','表达情绪','支持某人','回应已有评论','其他'],kind='multi',missing=('refused','skipped'),max_choices=3)
WHY_N=q('WHY_N','当时没有评论，哪些原因比较符合你的情况？最多选3项，可补充。',['没有可写内容','看看就够了','想继续浏览','没时间','构思费力','输入麻烦','担心出错','顾虑评价','想法已被说过','其他'],kind='multi',missing=('refused','skipped'),max_choices=3)
LIKE=[scale('LIKE01','当时你觉得，点赞能表达对这条内容或发布者的支持吗？','完全不能','非常能'),q('LIKE02','你刚才点赞或取消点赞，主要出于什么考虑？',['认同内容','支持发布者','标记看过','随手点击','改变想法','误操作','其他'])]
SHARE=[scale('SHARE01','如果在你平时使用的社交媒体遇到这条内容，你有多可能分享？','完全不可能','非常可能'),q('SHARE02_reason','假如分享，你主要会因为什么？',['有用','有趣','表达立场','提醒他人','维系关系','其他']),q('SHARE02_channel','假如分享，你会通过什么渠道？',['私聊','群聊','公开转发','其他'])]
END=[scale('END01','整体浏览体验与你平时使用社交媒体相比有多自然？','非常不自然','非常自然'),q('END02','你是否因为觉得研究希望你互动，而改变了自己的行为？',['没有','可能有','明显有','不确定'],allow_note=True),q('END03','浏览中是否出现技术问题？',['无','图片加载失败','按钮失灵','评论失败','卡顿','其他'],kind='multi',allow_note=True),q('END04','你觉得哪些题难理解？你认为研究想了解什么？',kind='text')]
END[2]['exclusive']=['0']
ALL=PRE+CORE+DISCUSSION+DETAIL+[WHY_C,WHY_N]+LIKE+SHARE+END

def recall_questions(state, extra, answers, diagnostic=False):
    from copy import deepcopy
    items=list(CORE)
    if state.get('discussion_opened'):
        items+=DISCUSSION
    if diagnostic:
        items+=DETAIL+[WHY_C if state.get('commented') else WHY_N]
    if extra:
        items+=LIKE[:1]
        if state.get('ever_liked'):
            items+=LIKE[1:]
        items+=SHARE[:1]
        if answers.get('V04_SHARE01',{}).get('value') in ('2','3','4','5'):
            items+=SHARE[1:]
    return deepcopy(items)
