import uuid
from datetime import datetime

from models import db


def utcnow():
    return datetime.utcnow()


def iso_utc(value):
    return f"{value.isoformat()}Z" if value else None


class StudyParticipant(db.Model):
    __tablename__ = 'study_participants'

    id = db.Column(db.Integer, primary_key=True)
    participant_id = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=False)
    session_id = db.Column(db.String(64), nullable=False)
    experiment_version = db.Column(db.String(32), default='3x3-mvp-1.0')
    consent = db.Column(db.Boolean, default=True)
    eligibility = db.Column(db.Boolean, default=True)
    is_test = db.Column(db.Boolean, default=False)
    initial_attitude = db.Column(db.Integer)
    forced_attitude_direction = db.Column(db.String(16))
    exclude_main_analysis = db.Column(db.Boolean, default=False)
    interaction_condition = db.Column(db.String(16))
    aggregation_condition = db.Column(db.String(16))
    experiment_status = db.Column(db.String(24), default='topic')
    current_posttest_page = db.Column(db.Integer, default=1)
    device_type = db.Column(db.String(32))
    screen_size = db.Column(db.String(32))
    browser = db.Column(db.String(160))
    topic_page_enter_time = db.Column(db.DateTime, default=utcnow)
    topic_page_leave_time = db.Column(db.DateTime)
    topic_page_duration_ms = db.Column(db.Integer)
    continue_button_click_time = db.Column(db.DateTime)
    assignment_time = db.Column(db.DateTime)
    discussion_started_at = db.Column(db.DateTime)
    discussion_ends_at = db.Column(db.DateTime)
    active_discussion_ms = db.Column(db.Integer, default=0)
    posttest_started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    max_scroll_depth = db.Column(db.Float, default=0)
    exposed_comment_count = db.Column(db.Integer, default=0)
    blur_count = db.Column(db.Integer, default=0)
    blur_duration_ms = db.Column(db.Integer, default=0)
    refreshed = db.Column(db.Boolean, default=False)
    task_requirements_met = db.Column(db.Boolean, default=False)
    low_quality_flag = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    __table_args__ = (db.UniqueConstraint('user_id', 'topic_id', name='uq_study_user_topic'),)

    def public_dict(self):
        return {
            'participant_id': self.participant_id,
            'topic_id': self.topic_id,
            'status': self.experiment_status,
            'current_posttest_page': self.current_posttest_page,
            'topic_page_enter_time': iso_utc(self.topic_page_enter_time),
            'discussion_started_at': iso_utc(self.discussion_started_at),
            'discussion_ends_at': iso_utc(self.discussion_ends_at),
            'active_discussion_ms': self.active_discussion_ms or 0,
            'completed_at': iso_utc(self.completed_at),
        }


class StudyComment(db.Model):
    __tablename__ = 'study_comments'

    id = db.Column(db.Integer, primary_key=True)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=False)
    source_comment_id = db.Column(db.String(64))
    parent_id = db.Column(db.Integer, db.ForeignKey('study_comments.id'))
    stance = db.Column(db.String(10), nullable=False)
    argument_category = db.Column(db.String(80), default='')
    civility_score = db.Column(db.Float)
    deliberative_quality_score = db.Column(db.Float)
    text_length = db.Column(db.Integer, nullable=False)
    fixed_like_count = db.Column(db.Integer, default=0)
    fixed_timestamp = db.Column(db.DateTime, nullable=False)
    normal_rank = db.Column(db.Integer, nullable=False)
    author_name = db.Column(db.String(80), nullable=False)
    content = db.Column(db.Text, nullable=False)
    material_set = db.Column(db.String(80), default='default')
    is_test = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    replies = db.relationship(
        'StudyComment',
        backref=db.backref('parent', remote_side=[id]),
        lazy=True,
    )


class ParticipantCommentOrder(db.Model):
    __tablename__ = 'participant_comment_order'

    id = db.Column(db.Integer, primary_key=True)
    participant_fk = db.Column(db.Integer, db.ForeignKey('study_participants.id'), nullable=False)
    comment_id = db.Column(db.Integer, db.ForeignKey('study_comments.id'), nullable=False)
    displayed_rank = db.Column(db.Integer, nullable=False)
    aggregation_condition = db.Column(db.String(16), nullable=False)
    stance = db.Column(db.String(10), nullable=False)
    exposure_status = db.Column(db.Boolean, default=False)
    first_visible_time = db.Column(db.DateTime)
    total_visible_duration_ms = db.Column(db.Integer, default=0)

    __table_args__ = (
        db.UniqueConstraint('participant_fk', 'comment_id', name='uq_participant_comment_order'),
    )


class StudyEventLog(db.Model):
    __tablename__ = 'study_event_logs'

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    participant_fk = db.Column(db.Integer, db.ForeignKey('study_participants.id'), nullable=False)
    participant_id = db.Column(db.String(36), nullable=False)
    session_id = db.Column(db.String(64), nullable=False)
    event_type = db.Column(db.String(64), nullable=False)
    event_timestamp = db.Column(db.DateTime, default=utcnow)
    page_name = db.Column(db.String(64))
    target_id = db.Column(db.String(64))
    event_payload = db.Column(db.Text, default='{}')


class StudyInteraction(db.Model):
    __tablename__ = 'study_interactions'

    id = db.Column(db.Integer, primary_key=True)
    participant_fk = db.Column(db.Integer, db.ForeignKey('study_participants.id'), nullable=False)
    comment_id = db.Column(db.Integer, db.ForeignKey('study_comments.id'), nullable=False)
    interaction_type = db.Column(db.String(16), nullable=False)
    interaction_status = db.Column(db.String(16), nullable=False, default='active')
    created_at = db.Column(db.DateTime, default=utcnow)


class StudyQuestionnaireResponse(db.Model):
    __tablename__ = 'study_questionnaire_responses'

    id = db.Column(db.Integer, primary_key=True)
    participant_fk = db.Column(db.Integer, db.ForeignKey('study_participants.id'), nullable=False)
    participant_id = db.Column(db.String(36), nullable=False)
    phase = db.Column(db.String(16), nullable=False)
    section_id = db.Column(db.String(64), nullable=False)
    item_id = db.Column(db.String(32), nullable=False)
    response_value = db.Column(db.Text, nullable=False)
    first_response_time = db.Column(db.DateTime, default=utcnow)
    final_response_time = db.Column(db.DateTime, default=utcnow)
    change_count = db.Column(db.Integer, default=0)
    submitted_at = db.Column(db.DateTime)

    __table_args__ = (
        db.UniqueConstraint('participant_fk', 'phase', 'item_id', name='uq_study_response_item'),
    )


class ParticipantAuthoredComment(db.Model):
    __tablename__ = 'participant_authored_comments'

    id = db.Column(db.Integer, primary_key=True)
    participant_fk = db.Column(db.Integer, db.ForeignKey('study_participants.id'), nullable=False)
    participant_id = db.Column(db.String(36), nullable=False)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    character_count = db.Column(db.Integer, nullable=False)
    submitted_at = db.Column(db.DateTime, default=utcnow)
    submission_failed = db.Column(db.Boolean, default=False)
    duplicate_submission = db.Column(db.Boolean, default=False)


class DistributionDragEvent(db.Model):
    __tablename__ = 'distribution_drag_events'

    id = db.Column(db.Integer, primary_key=True)
    participant_fk = db.Column(db.Integer, db.ForeignKey('study_participants.id'), nullable=False)
    participant_id = db.Column(db.String(36), nullable=False)
    drag_sequence = db.Column(db.Integer, nullable=False)
    support_percentage = db.Column(db.Integer, nullable=False)
    neutral_percentage = db.Column(db.Integer, nullable=False)
    oppose_percentage = db.Column(db.Integer, nullable=False)
    event_timestamp = db.Column(db.DateTime, default=utcnow)


class StudyPageSubmission(db.Model):
    __tablename__ = 'study_page_submissions'

    id = db.Column(db.Integer, primary_key=True)
    participant_fk = db.Column(db.Integer, db.ForeignKey('study_participants.id'), nullable=False)
    phase = db.Column(db.String(16), nullable=False)
    page_id = db.Column(db.String(64), nullable=False)
    entered_at = db.Column(db.DateTime)
    submitted_at = db.Column(db.DateTime, default=utcnow)
    duration_ms = db.Column(db.Integer)
