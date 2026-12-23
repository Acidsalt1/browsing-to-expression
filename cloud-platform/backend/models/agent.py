from datetime import datetime
from models import db


class AgentProfile(db.Model):
    __tablename__ = 'agent_profiles'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    external_agent_id = db.Column(db.String(64), unique=True, nullable=False)
    nickname = db.Column(db.String(50), nullable=False)
    mbti = db.Column(db.String(8), default='INTP')
    knowledge_breadth = db.Column(db.String(16), default='medium')
    emotion_style = db.Column(db.String(16), default='mild')
    activity_level = db.Column(db.String(16), default='normal')
    expertise_domain = db.Column(db.String(32), default='daily_life')
    openness = db.Column(db.String(16), default='moderate')
    stance_prior = db.Column(db.Text, default='{}')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='agent_profile', uselist=False)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'external_agent_id': self.external_agent_id,
            'nickname': self.nickname,
            'mbti': self.mbti,
            'knowledge_breadth': self.knowledge_breadth,
            'emotion_style': self.emotion_style,
            'activity_level': self.activity_level,
            'expertise_domain': self.expertise_domain,
            'openness': self.openness,
            'stance_prior': self.stance_prior,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat(),
        }


class AgentRun(db.Model):
    __tablename__ = 'agent_runs'

    id = db.Column(db.Integer, primary_key=True)
    experiment_id = db.Column(db.String(64), nullable=False)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=False)
    status = db.Column(db.String(20), default='idle')
    rounds_total = db.Column(db.Integer, default=0)
    current_round = db.Column(db.Integer, default=0)
    params = db.Column(db.Text, default='{}')
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'experiment_id': self.experiment_id,
            'topic_id': self.topic_id,
            'status': self.status,
            'rounds_total': self.rounds_total,
            'current_round': self.current_round,
            'params': self.params,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
        }


class AgentDecisionLog(db.Model):
    __tablename__ = 'agent_decision_logs'

    id = db.Column(db.Integer, primary_key=True)
    run_id = db.Column(db.Integer, db.ForeignKey('agent_runs.id'), nullable=False)
    experiment_id = db.Column(db.String(64), nullable=False)
    topic_id = db.Column(db.Integer, nullable=False)
    agent_profile_id = db.Column(db.Integer, db.ForeignKey('agent_profiles.id'), nullable=False)
    round_index = db.Column(db.Integer, default=0)
    request_payload = db.Column(db.Text, default='{}')
    response_payload = db.Column(db.Text, default='{}')
    action_type = db.Column(db.String(20), nullable=True)
    target_comment_id = db.Column(db.Integer, nullable=True)
    created_comment_id = db.Column(db.Integer, nullable=True)
    created_reaction_id = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), default='applied')
    error = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'run_id': self.run_id,
            'experiment_id': self.experiment_id,
            'topic_id': self.topic_id,
            'agent_profile_id': self.agent_profile_id,
            'round_index': self.round_index,
            'request_payload': self.request_payload,
            'response_payload': self.response_payload,
            'action_type': self.action_type,
            'target_comment_id': self.target_comment_id,
            'created_comment_id': self.created_comment_id,
            'created_reaction_id': self.created_reaction_id,
            'status': self.status,
            'error': self.error,
            'created_at': self.created_at.isoformat(),
        }
