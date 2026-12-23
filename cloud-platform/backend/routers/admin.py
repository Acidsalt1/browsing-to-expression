from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db
from models.user import User
from models.comment import Comment
from models.reaction import Reaction
from models.position import Position
from models.exposure import Exposure
from models.participant_condition import ParticipantCondition
from services.auth_helpers import get_current_user

ns = Namespace('admin', description='用户管理（管理员）')

# ========== API 文档模型 ==========

create_user_model = ns.model('AdminCreateUser', {
    'username': fields.String(required=True, description='用户名'),
    'password': fields.String(required=True, description='密码'),
    'email': fields.String(description='邮箱（可选）'),
    'role': fields.String(required=True, description='角色', enum=['participant', 'researcher', 'admin', 'agent']),
})

update_role_model = ns.model('AdminUpdateRole', {
    'role': fields.String(required=True, description='新角色', enum=['participant', 'researcher', 'admin', 'agent']),
})

toggle_active_model = ns.model('AdminToggleActive', {
    'is_active': fields.Boolean(required=True, description='是否启用'),
})

reset_password_model = ns.model('AdminResetPassword', {
    'new_password': fields.String(required=True, description='新密码'),
})


# ========== 辅助函数 ==========

def _get_current_user_or_error():
    """获取当前登录用户，不存在或已禁用则返回错误响应"""
    user = get_current_user()
    if not user:
        return None, ({'error': '用户不存在'}, 404)
    if not user.is_active:
        return None, ({'error': '账号已被禁用'}, 403)
    return user, None


# ========== 端点 ==========

@ns.route('/users')
class UserList(Resource):
    @jwt_required()
    def get(self):
        """获取所有用户列表"""
        current_user, err = _get_current_user_or_error()
        if err:
            return err
        users = User.query.order_by(User.created_at.desc()).all()
        return {'users': [u.to_dict() for u in users]}

    @jwt_required()
    @ns.expect(create_user_model)
    def post(self):
        """创建新用户"""
        current_user, err = _get_current_user_or_error()
        if err:
            return err

        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '')
        email = data.get('email', '').strip() or None
        role = data.get('role', 'participant')

        # 验证必填字段
        if not username or not password:
            return {'error': '用户名和密码不能为空'}, 400
        if len(username) < 2 or len(username) > 50:
            return {'error': '用户名长度需在 2-50 之间'}, 400
        if len(password) < 4:
            return {'error': '密码至少 4 位'}, 400
        if role not in ('participant', 'researcher', 'admin', 'agent'):
            return {'error': '无效的角色'}, 400

        # 唯一性检查
        if User.query.filter_by(username=username).first():
            return {'error': '用户名已存在'}, 409
        if email and User.query.filter_by(email=email).first():
            return {'error': '邮箱已被注册'}, 409

        # 创建用户
        user = User(username=username, email=email, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        return {'message': '用户创建成功', 'user': user.to_dict()}, 201


@ns.route('/users/<int:id>/role')
class UserRoleUpdate(Resource):
    @jwt_required()
    @ns.expect(update_role_model)
    def put(self, id):
        """修改用户角色"""
        current_user, err = _get_current_user_or_error()
        if err:
            return err

        user = User.query.get_or_404(id, description='用户不存在')

        # 禁止修改自己的角色
        if user.id == current_user.id:
            return {'error': '不能修改自己的角色'}, 400

        data = request.get_json()
        role = data.get('role')

        if role not in ('participant', 'researcher', 'admin', 'agent'):
            return {'error': '无效的角色'}, 400

        user.role = role
        db.session.commit()

        return {'message': '角色更新成功', 'user': user.to_dict()}


@ns.route('/users/<int:id>/active')
class UserActiveToggle(Resource):
    @jwt_required()
    @ns.expect(toggle_active_model)
    def put(self, id):
        """启用/禁用用户"""
        current_user, err = _get_current_user_or_error()
        if err:
            return err

        user = User.query.get_or_404(id, description='用户不存在')

        # 禁止禁用自己
        if user.id == current_user.id:
            return {'error': '不能禁用自己的账号'}, 400

        data = request.get_json()
        is_active = data.get('is_active')

        if is_active is None:
            return {'error': '缺少 is_active 参数'}, 400

        user.is_active = bool(is_active)
        db.session.commit()

        return {'message': '状态更新成功', 'user': user.to_dict()}


@ns.route('/users/<int:id>')
class UserDelete(Resource):
    @jwt_required()
    def delete(self, id):
        """删除用户（级联删除所有关联数据）"""
        current_user, err = _get_current_user_or_error()
        if err:
            return err

        user = User.query.get_or_404(id, description='用户不存在')

        # 禁止删除自己
        if user.id == current_user.id:
            return {'error': '不能删除自己的账号'}, 400

        # 级联删除关联数据
        Comment.query.filter_by(user_id=id).delete()
        Reaction.query.filter_by(user_id=id).delete()
        Position.query.filter_by(user_id=id).delete()
        Exposure.query.filter_by(user_id=id).delete()
        ParticipantCondition.query.filter_by(user_id=id).delete()

        db.session.delete(user)
        db.session.commit()

        return {'message': '用户已删除'}


@ns.route('/users/<int:id>/password')
class UserPasswordReset(Resource):
    @jwt_required()
    @ns.expect(reset_password_model)
    def put(self, id):
        """重置用户密码"""
        current_user, err = _get_current_user_or_error()
        if err:
            return err

        user = User.query.get_or_404(id, description='用户不存在')

        data = request.get_json()
        new_password = data.get('new_password', '')

        if len(new_password) < 4:
            return {'error': '新密码至少 4 位'}, 400

        user.set_password(new_password)
        db.session.commit()

        return {'message': '密码重置成功'}
