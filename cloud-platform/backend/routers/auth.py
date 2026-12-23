import hashlib
import hmac
import os

from flask import current_app, request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from models import db
from models.user import User

ns = Namespace('auth', description='用户认证')

# API 文档模型
register_model = ns.model('Register', {
    'username': fields.String(required=True, description='用户名'),
    'password': fields.String(required=True, description='密码'),
    'email': fields.String(description='邮箱（可选）'),
})

login_model = ns.model('Login', {
    'username': fields.String(required=True, description='用户名'),
    'password': fields.String(required=True, description='密码'),
})

participant_session_model = ns.model('ParticipantSession', {
    'participant_code': fields.String(required=True, description='招募编号或设备生成的匿名编号'),
    'age_confirmed': fields.Boolean(required=True, description='是否确认已满18周岁'),
    'first_time': fields.Boolean(description='是否首次参加本研究'),
})

update_profile_model = ns.model('UpdateProfile', {
    'username': fields.String(description='新用户名'),
    'email': fields.String(description='新邮箱'),
})


@ns.route('/register')
class Register(Resource):
    @ns.expect(register_model)
    def post(self):
        """注册新用户"""
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '')
        email = data.get('email', '').strip() or None

        # 验证
        if not username or not password:
            return {'error': '用户名和密码不能为空'}, 400

        if len(username) < 2 or len(username) > 50:
            return {'error': '用户名长度需在 2-50 之间'}, 400

        if len(password) < 4:
            return {'error': '密码至少 4 位'}, 400

        # 检查唯一性
        if User.query.filter_by(username=username).first():
            return {'error': '用户名已存在'}, 409

        if email and User.query.filter_by(email=email).first():
            return {'error': '邮箱已被注册'}, 409

        # 创建用户
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        # 生成 token
        access_token = create_access_token(identity=str(user.id))

        return {
            'message': '注册成功',
            'access_token': access_token,
            'user': user.to_dict(),
        }, 201


@ns.route('/login')
class Login(Resource):
    @ns.expect(login_model)
    def post(self):
        """用户登录"""
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '')

        if not username or not password:
            return {'error': '用户名和密码不能为空'}, 400

        user = User.query.filter_by(username=username).first()

        if not user or not user.check_password(password):
            return {'error': '用户名或密码错误'}, 401

        if not user.is_active:
            return {'error': '账号已被禁用'}, 403

        access_token = create_access_token(identity=str(user.id))

        return {
            'message': '登录成功',
            'access_token': access_token,
            'user': user.to_dict(),
        }


@ns.route('/participant-session')
class ParticipantSession(Resource):
    @ns.expect(participant_session_model)
    def post(self):
        """用简短进入表单创建或恢复匿名实验会话。"""
        data = request.get_json(silent=True) or {}
        participant_code = str(data.get('participant_code') or '').strip()
        if len(participant_code) < 4 or len(participant_code) > 100:
            return {'error': '实验编号长度需在4—100个字符之间'}, 400
        if data.get('age_confirmed') is not True:
            return {'error': '请先确认您已年满18周岁'}, 400

        secret = current_app.config['JWT_SECRET_KEY'].encode('utf-8')
        digest = hmac.new(secret, participant_code.casefold().encode('utf-8'), hashlib.sha256).hexdigest()
        username = f'p_{digest[:32]}'
        user = User.query.filter_by(username=username).first()
        created = False
        if user is None:
            user = User(username=username, role='participant')
            user.set_password(os.urandom(24).hex())
            db.session.add(user)
            db.session.commit()
            created = True
        if not user.is_active:
            return {'error': '该实验编号已被停用，请联系研究团队'}, 403

        access_token = create_access_token(identity=str(user.id))
        return {
            'message': '匿名实验会话已创建' if created else '已恢复此前的实验进度',
            'access_token': access_token,
            'participant_reference': digest[-8:].upper(),
            'user': user.to_dict(),
        }, 201 if created else 200


@ns.route('/me')
class Profile(Resource):
    @jwt_required()
    def get(self):
        """获取当前用户信息"""
        user_id = int(get_jwt_identity())
        user = User.query.get_or_404(user_id)
        return {'user': user.to_dict()}

    @jwt_required()
    @ns.expect(update_profile_model)
    def put(self):
        """更新个人资料"""
        user_id = int(get_jwt_identity())
        user = User.query.get_or_404(user_id)
        data = request.get_json()

        new_username = data.get('username', '').strip()
        new_email = data.get('email', '').strip() or None

        if new_username and new_username != user.username:
            if User.query.filter_by(username=new_username).first():
                return {'error': '用户名已存在'}, 409
            user.username = new_username

        if new_email != user.email:
            if new_email and User.query.filter_by(email=new_email).first():
                return {'error': '邮箱已被使用'}, 409
            user.email = new_email

        db.session.commit()
        return {'message': '更新成功', 'user': user.to_dict()}
