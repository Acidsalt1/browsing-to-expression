from datetime import datetime
from models import db


class Position(db.Model):
    __tablename__ = 'positions'

    id = db.Column(db.Integer, primary_key=True)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    stance = db.Column(db.String(10), nullable=False)  # support / oppose / neutral
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 每人对每个话题只能有一个立场
    __table_args__ = (db.UniqueConstraint('topic_id', 'user_id'),)
