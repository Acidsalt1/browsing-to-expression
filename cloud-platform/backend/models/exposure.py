from datetime import datetime
from models import db


class Exposure(db.Model):
    __tablename__ = 'exposures'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=False)
    condition_id = db.Column(db.String(5), nullable=False)  # 'A', 'A1', 'A2', 'B', 'B1', 'B2', 'C', 'D'
    comment_ids = db.Column(db.Text, default='[]')  # JSON字符串，用户看到的评论ID列表
    time_spent = db.Column(db.Integer, default=0)  # 停留时间（秒）
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
