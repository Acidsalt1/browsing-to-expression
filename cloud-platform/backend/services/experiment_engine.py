"""
实验主流程引擎

将 ContentFilter（质）、QuantityControl（量）、Position（立场）三个模块
串联成完整的实验流程。

实验流程：
1. 确定用户所属实验条件（condition_id）
2. 获取/提交用户对该话题的立场（stance）
3. 获取该话题的所有评论
4. 根据 content_filter 过滤评论（质）—— 用户看到哪些评论
5. 根据 quantity 限制评论数量（量）—— 用户看到多少评论
6. 记录 Exposure（用户看到了什么、停留多久）
7. 返回实验展示数据给前端渲染

理论背景：
- 位置效应（Position Effect）：用户在信息网络中的位置决定了
  其接触到的信息范围和倾向，进而影响其立场判断
- 本实验通过操纵"位置"（8个条件），检验不同信息暴露模式
  对立场形成和转变的影响
"""

import json
from models import db
from models.comment import Comment
from models.position import Position
from models.exposure import Exposure
from services.experiment_config import EXPERIMENT_CONDITIONS
from services.content_filter import filter_comments
from services.quantity_control import apply_quantity_limit


def run_experiment(user_id, topic_id, condition_id):
    """
    执行完整的实验流程，返回前端渲染所需的全部数据

    参数:
        user_id      : 用户ID
        topic_id     : 话题ID
        condition_id : 实验条件ID（'A', 'A1', 'A2', 'B', 'B1', 'B2', 'C', 'D'）

    返回:
        dict: {
            'success': bool,
            'error': str or None,
            'data': {
                'condition_id': str,         # 实验条件ID
                'condition_name': str,        # 条件名称
                'position': str,             # 位置类型
                'can_interact': bool,         # 是否可互动
                'show_global_stats': bool,    # 是否显示全局统计
                'user_stance': str or None,   # 用户当前立场
                'comments': [...],            # 过滤+限制后的评论列表
                'total_available': int,       # 过滤后总条数
                'shown_count': int,           # 实际展示条数
                'time_limit': int or None,    # 时间限制（秒）
                'stance_summary': dict,       # 立场统计（仅条件D）
                'exposure_id': int,           # 暴露记录ID
            }
        }
    """

    # ================================================================
    # Step 1: 验证实验条件
    # ================================================================
    condition = EXPERIMENT_CONDITIONS.get(condition_id)
    if not condition:
        return {'success': False, 'error': f'未知实验条件: {condition_id}', 'data': None}

    # ================================================================
    # Step 2: 获取用户立场
    # 用户的立场决定了同质/异质过滤的方向
    # 如果用户尚未表态，stance 为 None，过滤函数会做降级处理
    # ================================================================
    position = Position.query.filter_by(
        topic_id=topic_id, user_id=user_id
    ).first()
    user_stance = position.stance if position else None

    # ================================================================
    # Step 3: 获取该话题的所有评论
    # 按 created_at 排序，保证展示顺序一致
    # ================================================================
    all_comments = Comment.query.filter_by(
        topic_id=topic_id
    ).order_by(Comment.created_at).all()

    # ================================================================
    # Step 4: 内容过滤（质）
    # 根据实验条件中的 content_filter 决定用户看到哪些评论
    # 这是实验的核心操纵变量之一
    # ================================================================
    filtered = filter_comments(user_stance, all_comments, condition, topic_id)

    # ================================================================
    # Step 5: 数量限制（量）
    # 根据实验条件中的 quantity 决定用户看到多少评论
    # 这是实验的另一个核心操纵变量
    # ================================================================
    limited = apply_quantity_limit(filtered['comments'], condition)

    # ================================================================
    # Step 6: 记录 Exposure
    # 记录用户在本次实验中看到了哪些评论，用于后续数据分析
    # 这是实验数据的原始记录，极其重要
    # ================================================================
    comment_ids = [c.id for c in limited['comments']]
    exposure = Exposure(
        user_id=user_id,
        topic_id=topic_id,
        condition_id=condition_id,
        comment_ids=json.dumps(comment_ids),
    )
    db.session.add(exposure)
    db.session.commit()

    # ================================================================
    # Step 7: 组装返回数据
    # 前端根据这些数据渲染实验界面
    # ================================================================
    comments_data = []
    for c in limited['comments']:
        comments_data.append({
            'id': c.id,
            'user_id': c.user_id,
            'content': c.content,
            'parent_id': c.parent_id,
            'created_at': c.created_at.isoformat(),
        })

    data = {
        'condition_id': condition_id,
        'condition_name': condition['name'],
        'position': condition['position'],
        'can_interact': condition['can_interact'],
        'show_global_stats': condition['show_global_stats'],
        'user_stance': user_stance,
        'comments': comments_data,
        'total_available': limited['total_available'],
        'shown_count': limited['shown_count'],
        'time_limit': limited['time_limit'],
        'stance_summary': filtered.get('stance_summary'),
        'exposure_id': exposure.id,
    }

    return {'success': True, 'error': None, 'data': data}
