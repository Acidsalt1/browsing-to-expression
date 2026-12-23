"""
暴露内容过滤模块（质）

根据实验条件中的 content_filter 设置，决定用户能看到哪些评论。
每个评论的"立场"由评论者的 Position 决定。

理论背景：
- 同质过滤（HOMOGENEOUS）：模拟信息茧房，用户只看到与自己立场一致的内容，
  可能导致立场极化（Confirmation Bias / 态度强化）
- 异质过滤（HETEROGENEOUS）：反向茧房，强制接触对立观点，
  可能导致立场修正或逆火效应（Backfire Effect）
- 随机抽样（RANDOM_SAMPLE）：模拟偶然接触，不偏向任何立场，
  用于建立"低暴露外部基线"
- 均衡完整（BALANCED_FULL）：上帝视角，提供全部信息和立场摘要，
  用于建立"理想知情"上限
"""

import random
from models.position import Position
from services.experiment_config import ContentFilter


def get_comment_stance_map(topic_id):
    """
    获取某话题下每个评论者的立场映射

    返回: {user_id: stance} 字典，如 {1: 'support', 2: 'oppose', 3: 'neutral'}
    如果某用户未表态，则 stance 为 None
    """
    positions = Position.query.filter_by(topic_id=topic_id).all()
    return {p.user_id: p.stance for p in positions}


def filter_comments(user_stance, all_comments, condition, topic_id):
    """
    根据实验条件过滤评论列表

    参数:
        user_stance   : 当前用户的立场（'support'/'oppose'/'neutral'/None）
        all_comments  : 该话题下的所有评论（Comment 对象列表）
        condition     : 实验条件字典（来自 EXPERIMENT_CONDITIONS）
        topic_id      : 话题ID（用于查询评论者立场）

    返回:
        dict: {
            'comments': [...],           # 过滤后的评论列表
            'stance_summary': {...},     # 各立场摘要（仅 BALANCED_FULL 时有值）
        }
    """
    content_filter = condition['content_filter']

    # 获取每个评论者的立场
    stance_map = get_comment_stance_map(topic_id)

    # 为每条评论标注评论者立场
    comments_with_stance = []
    for c in all_comments:
        comments_with_stance.append({
            'comment': c,
            'author_stance': stance_map.get(c.user_id),  # 评论者的立场
        })

    # 默认结果
    result = {
        'comments': all_comments,
        'stance_summary': None,
    }

    if content_filter == ContentFilter.NO_FILTER:
        # ============================================================
        # 无过滤：全量可见（基线条件 A, A2, B, B2）
        # 不做任何筛选，用户看到所有评论
        # ============================================================
        pass

    elif content_filter == ContentFilter.HOMOGENEOUS:
        # ============================================================
        # 同质过滤：仅展示与用户立场一致的评论（条件 A1, B1）
        # 模拟信息茧房：用户只看到"自己人"的观点
        # 实验假设：同质暴露 → 立场极化（Group Polarization）
        # ============================================================
        if user_stance:
            filtered = [
                item['comment'] for item in comments_with_stance
                if item['author_stance'] == user_stance
            ]
            result['comments'] = filtered
        # 如果用户尚未表态，则显示全部（无法判断"同质"）

    elif content_filter == ContentFilter.HETEROGENEOUS:
        # ============================================================
        # 异质过滤：仅展示与用户立场不一致的评论（备用）
        # 强制接触对立观点，检验是否导致立场修正或逆火效应
        # ============================================================
        if user_stance:
            filtered = [
                item['comment'] for item in comments_with_stance
                if item['author_stance'] != user_stance and item['author_stance'] is not None
            ]
            result['comments'] = filtered

    elif content_filter == ContentFilter.RANDOM_SAMPLE:
        # ============================================================
        # 随机抽样：按平衡比例从各立场抽取评论（条件 C）
        # 模拟"偶然接触"的信息环境，不偏向任何立场
        # 使用随机种子保证可复现：seed = topic_id + user_id 的哈希
        # ============================================================
        # 按立场分组
        stance_groups = {'support': [], 'oppose': [], 'neutral': [], None: []}
        for item in comments_with_stance:
            stance_groups[item['author_stance']].append(item['comment'])

        # 确定总抽样数量（由 limit_value 控制，条件C默认15条）
        total_sample = condition.get('limit_value', 15)

        # 计算每个立场应该抽多少条（等比例分配）
        non_empty_groups = [k for k in stance_groups if stance_groups[k]]
        if not non_empty_groups:
            result['comments'] = []
            return result

        per_group = max(1, total_sample // len(non_empty_groups))

        # 设置随机种子以保证可复现
        random.seed(topic_id * 10000 + (user_stance or 'none').__hash__() % 10000)

        sampled = []
        for stance_key in non_empty_groups:
            group_comments = stance_groups[stance_key]
            # 每个立场最多抽 per_group 条
            n = min(per_group, len(group_comments))
            sampled.extend(random.sample(group_comments, n))

        random.shuffle(sampled)
        result['comments'] = sampled

    elif content_filter == ContentFilter.BALANCED_FULL:
        # ============================================================
        # 均衡完整：全量展示 + 各立场摘要（条件 D）
        # "上帝视角"：用户看到所有评论，并获得全局立场统计
        # 实验假设：完整信息 → 最接近真实的舆论感知
        # ============================================================
        # 统计各立场数量
        stance_counts = {'support': 0, 'oppose': 0, 'neutral': 0, 'unknown': 0}
        stance_examples = {'support': [], 'oppose': [], 'neutral': []}

        for item in comments_with_stance:
            s = item['author_stance']
            if s in stance_counts:
                stance_counts[s] += 1
                # 每个立场最多保存3条代表性评论摘要
                if len(stance_examples[s]) < 3:
                    stance_examples[s].append({
                        'id': item['comment'].id,
                        'user_id': item['comment'].user_id,
                        'content': item['comment'].content[:50] + ('...' if len(item['comment'].content) > 50 else ''),
                    })
            else:
                stance_counts['unknown'] += 1

        # 计算比例
        total = sum(stance_counts.values()) or 1
        stance_summary = {
            'counts': stance_counts,
            'percentages': {k: round(v / total * 100, 1) for k, v in stance_counts.items()},
            'examples': stance_examples,
            'total_comments': len(all_comments),
        }
        result['stance_summary'] = stance_summary

    return result
