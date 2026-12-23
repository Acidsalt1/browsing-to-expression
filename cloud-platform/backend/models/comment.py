from datetime import datetime
from models import db


class Comment(db.Model):
    __tablename__ = 'comments'

    id = db.Column(db.Integer, primary_key=True)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey('comments.id'), nullable=True)
    content = db.Column(db.Text, nullable=False)
    stance = db.Column(db.String(10), nullable=True)
    is_agent = db.Column(db.Boolean, default=False)
    agent_profile_id = db.Column(db.Integer, db.ForeignKey('agent_profiles.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 回复：一条评论可以有多个子回复
    replies = db.relationship('Comment', backref=db.backref('parent', remote_side=[id]), lazy=True)
    # 点赞点踩
    reactions = db.relationship('Reaction', backref='comment', lazy=True)
