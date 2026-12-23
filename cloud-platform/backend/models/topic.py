from datetime import datetime
from models import db


class Topic(db.Model):
    __tablename__ = 'topics'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default='')
    domain = db.Column(db.String(32), default='daily_life')
    stance_anchor = db.Column(db.String(10), default='neutral')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    comments = db.relationship('Comment', backref='topic', lazy=True)
