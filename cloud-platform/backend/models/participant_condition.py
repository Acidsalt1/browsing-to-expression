from datetime import datetime
from models import db


class ParticipantCondition(db.Model):
    __tablename__ = 'participant_conditions'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=False)
    condition_id = db.Column(db.String(5), nullable=False)  # 'A', 'A1', ..., 'D'
    assigned_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 每人对每个话题只能被分配一个条件
    __table_args__ = (db.UniqueConstraint('user_id', 'topic_id'),)

    user = db.relationship('User', backref='conditions')
    topic = db.relationship('Topic', backref='participant_conditions')
