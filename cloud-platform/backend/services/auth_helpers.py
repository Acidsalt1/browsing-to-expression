"""
认证辅助模块

提供从 JWT 中获取当前用户信息的便捷函数，
供各 router 复用，避免重复代码。
"""

from flask_jwt_extended import get_jwt_identity
from models.user import User


def get_current_user_id():
    """从 JWT 中获取当前用户 ID"""
    return int(get_jwt_identity())


def get_current_user():
    """从 JWT 中获取当前用户对象，未找到返回 None"""
    user_id = get_current_user_id()
    return User.query.get(user_id)
