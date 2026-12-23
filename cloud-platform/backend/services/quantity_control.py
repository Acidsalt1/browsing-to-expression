"""
暴露数量控制模块（量）

根据实验条件中的 quantity 设置，决定用户能看到多少评论。
数量控制模拟了"有限注意力"这一现实约束。

理论背景：
- 有限注意力（Limited Attention）：现实中用户不会阅读所有评论，
  有限暴露可能导致对舆论环境的误判（Availability Heuristic / 可得性偏差）
- 按条数限制（LIMIT_BY_COUNT）：模拟用户只浏览前几条评论就离开的场景
- 按时间限制（LIMIT_BY_TIME）：模拟用户短暂浏览后被迫离开的场景
  （可用于检验时间压力对立场判断的影响）
"""

from services.experiment_config import QuantityControl


def apply_quantity_limit(comment_list, condition):
    """
    根据实验条件对评论列表进行数量限制

    参数:
        comment_list : 已经过 content_filter 过滤的评论列表
        condition    : 实验条件字典（来自 EXPERIMENT_CONDITIONS）

    返回:
        dict: {
            'comments': [...],           # 限制后的评论列表
            'time_limit': None/int,      # 时间限制（秒），仅 LIMIT_BY_TIME 时有值
            'total_available': int,       # 过滤后但未限制前的总条数
            'shown_count': int,           # 实际展示条数
        }
    """
    quantity_type = condition['quantity']
    limit_value = condition.get('limit_value')
    total_available = len(comment_list)

    result = {
        'comments': comment_list,
        'time_limit': None,
        'total_available': total_available,
        'shown_count': total_available,
    }

    if quantity_type == QuantityControl.UNLIMITED:
        # ============================================================
        # 无限制：展示所有符合条件的评论（条件 A, A1, B, B1, D）
        # 基线条件，不做任何裁剪
        # ============================================================
        pass

    elif quantity_type == QuantityControl.LIMIT_BY_COUNT:
        # ============================================================
        # 按条数限制：仅展示前 N 条评论（条件 A2, B2, C）
        # 模拟有限注意力：用户只看到部分评论
        # 实验假设：有限暴露 → 对舆论环境的感知偏差
        #   例如实际60%支持，但用户只看到前20条中80%反对 → 误判舆论
        # ============================================================
        if limit_value and total_available > limit_value:
            result['comments'] = comment_list[:limit_value]
            result['shown_count'] = limit_value

    elif quantity_type == QuantityControl.LIMIT_BY_TIME:
        # ============================================================
        # 按时间限制：展示N秒后自动跳转（备用条件）
        # 不在此处裁剪评论，而是返回 time_limit 让前端控制
        # 前端倒计时结束后自动跳转到问卷页面
        # 实验假设：时间压力 → 浅层加工 → 更依赖启发式判断
        # ============================================================
        result['time_limit'] = limit_value  # 秒数，如 60 表示60秒

    return result
