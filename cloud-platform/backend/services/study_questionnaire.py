"""正式研究问卷配置。

题号与《位置效应与讨论感知研究_正式问卷_Y2三维修正版》保持一致。
内部比例题仍使用三个稳定字段保存，便于既有导出和计分流程继续工作。
"""


def scale_item(item_id, text, *, left='非常不同意', right='非常同意', required=True):
    return {
        'id': item_id,
        'type': 'scale',
        'required': required,
        'text': text,
        'min': 1,
        'max': 7,
        'left': left,
        'right': right,
    }


PRETEST_ITEMS = [
    scale_item('Q1', '对于该议题，您的总体立场更接近哪一端？', left='明确反对', right='明确支持'),
    scale_item('Q2', '这个议题与我个人的生活、利益或经历较为相关。'),
    scale_item('Q3', '在参加本研究前，我已经比较了解该议题。'),
]


POSTTEST_PAGES = [
    {
        'id': 'distribution',
        'title': '您看到的观点分布',
        'instruction': 'Q4. 请根据您刚才看到的评论，估计整个评论区中支持、中立和反对意见所占的比例。三项必须合计为100%。',
        'items': [{'id': 'perceived_distribution', 'type': 'distribution', 'required': True}],
    },
    {
        'id': 'discussion_evaluation',
        'title': '对这场讨论的评价',
        'instruction': '请评价您刚才看到的整场讨论，而不是其中某一条评论。1表示“非常不同意”，7表示“非常同意”。',
        'items': [
            scale_item('Q5', '评论中可以辨认出至少两种实质不同的观点。'),
            scale_item('Q6', '即使是相对少数的立场，在评论区中也能够被注意到。'),
            scale_item('Q7', '除了立场结论，评论还呈现了不同的理由或关注点。'),
            {**scale_item('attention_check_1', '为确认您认真作答，请在本题选择数字2。'), 'label': '注意力检查1'},
            scale_item('Q8', '评论者主要针对观点本身，而不是攻击评论者本人。'),
            scale_item('Q9', '不同意见者在讨论中基本得到了尊重。'),
            scale_item('Q10', '评论中出现了人身攻击、嘲讽或贬低。'),
            scale_item('Q11', '即使存在明显分歧，评论者的表达方式总体仍较为克制。'),
            scale_item('Q12', '评论者通常给出了支持自身立场的理由。'),
            scale_item('Q13', '评论中提供了有助于判断该议题的事实、证据或具体例子。'),
            scale_item('Q14', '评论者对他人的论点作出了实质回应。'),
            scale_item('Q15', '评论者在反驳不同意见时，回应了对方实际提出的理由。'),
            scale_item('Q16', '这场讨论有助于澄清分歧或识别可能的共识。'),
        ],
    },
    {
        'id': 'attitude_posttest',
        'title': '互动体验与观点后测',
        'items': [
            scale_item('Q17', '在浏览评论之后，您对该议题的总体立场更接近哪一端？', left='明确反对', right='明确支持'),
            scale_item('Q18', '浏览评论后，我对自己在该议题上的立场更加确定。'),
        ],
    },
    {
        'id': 'openness',
        'title': '在线讨论参与者特征：异见开放性',
        'instruction': '下面的问题用于了解您平时接触和参与在线讨论的偏好与习惯。请根据真实情况作答。',
        'items': [
            scale_item('Q19', '即使我已经形成观点，我仍愿意认真阅读相反意见。'),
            scale_item('Q20', '不同立场的评论有助于我更全面地理解问题。'),
            scale_item('Q21', '当大多数评论与我的观点相反时，我通常不想继续阅读。'),
        ],
    },
    {
        'id': 'information_preferences',
        'title': '在线讨论参与者特征：信息接触偏好',
        'items': [
            scale_item('Q24', '浏览评论时，我会优先阅读与自己观点相同的评论。'),
            scale_item('Q25', '我会主动寻找与自己观点不同的评论。'),
            {**scale_item('attention_check_2', '为确认您认真作答，请在本题选择数字6。'), 'label': '注意力检查2'},
        ],
    },
    {
        'id': 'online_behavior',
        'title': '在线讨论参与者特征：在线互动行为习惯',
        'instruction': '过去三个月中，当您在社交媒体或新闻平台浏览公共议题时，您进行以下行为的频率如何？',
        'items': [
            scale_item('Q26', '阅读公共议题的评论区。', left='从不', right='几乎每次都会'),
            scale_item('Q27', '给评论点赞、点踩或用其他方式表达态度。', left='从不', right='几乎每次都会'),
            scale_item('Q28', '发表评论或回复其他用户。', left='从不', right='几乎每次都会'),
            scale_item('Q29', '浏览评论区后，不点赞、不回复，也不发表评论。', left='从不', right='几乎每次都会'),
        ],
    },
    {
        'id': 'expression_conflict',
        'title': '在线讨论参与者特征：表达与冲突倾向',
        'items': [
            scale_item('Q30', '即使知道别人可能反对，我也愿意公开表达自己的观点。'),
            scale_item('Q31', '在存在明显分歧的讨论中，我通常选择保持沉默。'),
            scale_item('Q32', '与别人发生观点冲突时，我仍能继续讨论问题本身。'),
        ],
    },
    {
        'id': 'demographics',
        'title': '基本信息',
        'instruction': '以下信息仅用于描述样本整体特征。您可以选择“不便回答”或跳过不愿回答的题目。',
        'items': [
            {'id': 'Q33', 'type': 'number', 'required': False, 'text': '年龄', 'min': 18, 'max': 120},
            {'id': 'Q34', 'type': 'single', 'required': False, 'text': '性别', 'options': ['男', '女', '非二元／其他', '不便回答']},
            {'id': 'Q35', 'type': 'single', 'required': False, 'text': '最高学历', 'options': ['高中及以下', '大专', '本科', '硕士', '博士及以上', '不便回答']},
            {'id': 'Q36', 'type': 'single', 'required': False, 'text': '当前主要身份', 'options': ['在校学生', '全职工作', '兼职／自由职业', '待业', '退休', '其他']},
            {'id': 'Q37', 'type': 'single', 'required': False, 'text': '平均每天使用社交媒体的时间', 'options': ['少于30分钟', '30—60分钟', '1—2小时', '2—4小时', '4小时以上']},
        ],
    },
    {
        'id': 'quality_feedback',
        'title': '作答质量与补充反馈',
        'items': [
            scale_item('Q38', '我认真阅读了评论区中展示的内容。'),
            scale_item('Q39', '我能够理解本问卷中的问题。'),
            {'id': 'Q40', 'type': 'textarea', 'required': False, 'text': '如果您愿意，请简要说明刚才的评论区中什么内容最影响您的判断。'},
        ],
    },
]


def required_item_ids(page):
    return [item['id'] for item in page['items'] if item.get('required')]
