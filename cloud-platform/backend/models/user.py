from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from models import db


ANONYMOUS_ADJECTIVES = ('青竹', '远山', '晨星', '清风', '微光', '云帆', '新芽', '静水', '晴空', '白露', '流萤', '松涛')
ANONYMOUS_NOUNS = ('海豚', '雨燕', '松鼠', '白鲸', '云雀', '萤火', '河狸', '海鸥', '山雀', '锦鲤', '小鹿', '信天翁')


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True)
    role = db.Column(db.String(20), default='participant')  # participant / researcher / admin
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        """设置密码（哈希存储）"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """验证密码"""
        return check_password_hash(self.password_hash, password)

    @property
    def display_name(self):
        """为自动参与者生成稳定、易识别且不含个人信息的称号。"""
        if self.role != 'participant' or not self.username.startswith('p_'):
            return self.username
        try:
            seed = int(self.username[2:18], 16)
        except (TypeError, ValueError):
            seed = self.id or 0
        adjective = ANONYMOUS_ADJECTIVES[seed % len(ANONYMOUS_ADJECTIVES)]
        noun = ANONYMOUS_NOUNS[(seed // len(ANONYMOUS_ADJECTIVES)) % len(ANONYMOUS_NOUNS)]
        suffix = seed % 1_000_000
        return f'{adjective}{noun}-{suffix:06d}'

    def to_dict(self):
        """转为字典（不含密码）"""
        is_anonymous = self.role == 'participant' and self.username.startswith('p_')
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'display_name': self.display_name,
            'is_anonymous': is_anonymous,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat(),
        }
