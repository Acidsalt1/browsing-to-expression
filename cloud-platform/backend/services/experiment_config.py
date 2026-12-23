"""
实验配置模块

本模块定义了"位置效应 & 信息茧房"实验的核心配置：
- ContentFilter（暴露内容控制/质）：决定用户能看到哪些评论
- QuantityControl（暴露数量控制/量）：决定用户能看到多少评论
- EXPERIMENT_CONDITIONS：8个实验条件的完整定义

理论背景：
- 位置效应（Position Effect）：用户所处信息位置影响其立场
- 信息茧房（Filter Bubble）：同质化内容加剧立场极化
- 感知偏差（Perception Bias）：有限暴露导致对舆论环境的误判
"""

from enum import Enum


class ContentFilter(Enum):
    """
    暴露内容控制（质）—— 决定用户看到哪些评论

    NO_FILTER       : 无过滤，全量可见（基线条件）
    HOMOGENEOUS     : 同质过滤，仅展示与用户立场一致的评论（模拟信息茧房）
    HETEROGENEOUS   : 异质过滤，仅展示与用户立场不一致的评论（反向茧房，备用）
    RANDOM_SAMPLE   : 随机抽样，按平衡比例从各立场抽取评论（外部随机基线）
    BALANCED_FULL   : 全量+均衡摘要，展示全部评论并提供各立场摘要（上帝视角）
    """
    NO_FILTER = 'no_filter'
    HOMOGENEOUS = 'homogeneous'
    HETEROGENEOUS = 'heterogeneous'
    RANDOM_SAMPLE = 'random_sample'
    BALANCED_FULL = 'balanced_full'


class QuantityControl(Enum):
    """
    暴露数量控制（量）—— 决定用户看到多少评论

    UNLIMITED       : 无限制，展示所有符合条件的评论
    LIMIT_BY_COUNT  : 按条数限制，仅展示前N条（模拟有限注意力）
    LIMIT_BY_TIME   : 按时间限制，展示N秒后自动跳转（模拟短暂浏览，备用）
    """
    UNLIMITED = 'unlimited'
    LIMIT_BY_COUNT = 'limit_by_count'
    LIMIT_BY_TIME = 'limit_by_time'


# ============================================================
# 8个实验条件定义
# ============================================================
# 每个条件包含：
#   position          : 位置条件（内部参与/内部只读/外部随机/全局完整）
#   content_filter    : 暴露内容控制（质）
#   quantity          : 暴露数量控制（量）
#   can_interact      : 用户是否可以发评论/点赞（内部参与=True，只读=False）
#   limit_value       : 数量限制的具体值（仅 LIMIT_BY_COUNT/LIMIT_BY_TIME 时有效）
#   show_global_stats : 是否显示全局立场统计（仅条件D为True）

EXPERIMENT_CONDITIONS = {
    # --- 内部参与组（Internal Participation）---
    'A': {
        'name': '经典内部参与基线',
        'position': 'internal_participate',
        'content_filter': ContentFilter.NO_FILTER,
        'quantity': QuantityControl.UNLIMITED,
        'can_interact': True,
        'limit_value': None,
        'show_global_stats': False,
        # 研究目的：无任何干预的基线，用于与其他条件对比
    },
    'A1': {
        'name': '参与+信息茧房极端',
        'position': 'internal_participate',
        'content_filter': ContentFilter.HOMOGENEOUS,
        'quantity': QuantityControl.UNLIMITED,
        'can_interact': True,
        'limit_value': None,
        'show_global_stats': False,
        # 研究目的：参与互动+仅看同立场评论，检验信息茧房对立场极化的影响
    },
    'A2': {
        'name': '参与+有限注意力',
        'position': 'internal_participate',
        'content_filter': ContentFilter.NO_FILTER,
        'quantity': QuantityControl.LIMIT_BY_COUNT,
        'can_interact': True,
        'limit_value': 20,
        'show_global_stats': False,
        # 研究目的：参与互动但仅看20条，检验有限注意力对立场感知的影响
    },

    # --- 内部只读组（Internal Read-Only）---
    'B': {
        'name': '纯暴露基线',
        'position': 'internal_readonly',
        'content_filter': ContentFilter.NO_FILTER,
        'quantity': QuantityControl.UNLIMITED,
        'can_interact': False,
        'limit_value': None,
        'show_global_stats': False,
        # 研究目的：只看不互动的基线，与A对比检验"参与"本身的影响
    },
    'B1': {
        'name': '只读+茧房',
        'position': 'internal_readonly',
        'content_filter': ContentFilter.HOMOGENEOUS,
        'quantity': QuantityControl.UNLIMITED,
        'can_interact': False,
        'limit_value': None,
        'show_global_stats': False,
        # 研究目的：只读+同质过滤，与A1对比检验"参与"对茧房效应的调节作用
    },
    'B2': {
        'name': '只读+有限注意力',
        'position': 'internal_readonly',
        'content_filter': ContentFilter.NO_FILTER,
        'quantity': QuantityControl.LIMIT_BY_COUNT,
        'can_interact': False,
        'limit_value': 20,
        'show_global_stats': False,
        # 研究目的：只读+仅看20条，与A2对比
    },

    # --- 外部随机组（External Random）---
    'C': {
        'name': '低暴露外部基线',
        'position': 'external_random',
        'content_filter': ContentFilter.RANDOM_SAMPLE,
        'quantity': QuantityControl.LIMIT_BY_COUNT,
        'can_interact': False,
        'limit_value': 15,
        'show_global_stats': False,
        # 研究目的：随机抽样15条平衡评论，模拟"偶然接触"的信息环境
    },

    # --- 全局完整组（Global Full）---
    'D': {
        'name': '上帝视角基线',
        'position': 'global_full',
        'content_filter': ContentFilter.BALANCED_FULL,
        'quantity': QuantityControl.UNLIMITED,
        'can_interact': True,
        'limit_value': None,
        'show_global_stats': True,
        # 研究目的：完整信息+全局统计，作为"理想知情"的上限对照
    },
}
