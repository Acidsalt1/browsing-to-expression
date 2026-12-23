import os

from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_restx import Api, Resource
from sqlalchemy import text

from models import db
from models.agent import AgentDecisionLog, AgentProfile, AgentRun
from models.comment import Comment
from models.experiment_setting import ExperimentSetting
from models.exposure import Exposure
from models.participant_condition import ParticipantCondition
from models.position import Position
from models.questionnaire import QuestionnaireResponse
from models.reaction import Reaction
from models.study import (
    DistributionDragEvent,
    ParticipantAuthoredComment,
    ParticipantCommentOrder,
    StudyComment,
    StudyEventLog,
    StudyInteraction,
    StudyPageSubmission,
    StudyParticipant,
    StudyQuestionnaireResponse,
)
from models.topic import Topic
from models.user import User
from browse.api import bp as browse_bp, BrowseRecord
from routers.admin import ns as admin_ns
from routers.agent import ns as agent_ns
from routers.auth import ns as auth_ns
from routers.comments import ns as comments_ns
from routers.experiment import ns as experiment_ns
from routers.questionnaire import ns as questionnaire_ns
from routers.reactions import ns as reactions_ns
from routers.study import ns as study_ns
from routers.study_admin import ns as study_admin_ns
from routers.topics import ns as topics_ns


def ensure_legacy_schema():
    """为旧版 SQLite 包补充原平台曾新增但未迁移的字段。"""
    if not db.engine.url.drivername.startswith('sqlite'):
        return

    def columns(table_name):
        rows = db.session.execute(text(f'PRAGMA table_info({table_name})')).fetchall()
        return {row[1] for row in rows}

    topic_columns = columns('topics')
    if 'domain' not in topic_columns:
        db.session.execute(text("ALTER TABLE topics ADD COLUMN domain VARCHAR(32) DEFAULT 'daily_life'"))
    if 'stance_anchor' not in topic_columns:
        db.session.execute(text("ALTER TABLE topics ADD COLUMN stance_anchor VARCHAR(10) DEFAULT 'neutral'"))

    comment_columns = columns('comments')
    if 'stance' not in comment_columns:
        db.session.execute(text('ALTER TABLE comments ADD COLUMN stance VARCHAR(10)'))
    if 'is_agent' not in comment_columns:
        db.session.execute(text('ALTER TABLE comments ADD COLUMN is_agent BOOLEAN DEFAULT 0'))
    if 'agent_profile_id' not in comment_columns:
        db.session.execute(text('ALTER TABLE comments ADD COLUMN agent_profile_id INTEGER'))

    study_participant_columns = columns('study_participants')
    if 'topic_page_duration_ms' not in study_participant_columns:
        db.session.execute(text('ALTER TABLE study_participants ADD COLUMN topic_page_duration_ms INTEGER'))
    if 'active_discussion_ms' not in study_participant_columns:
        db.session.execute(text('ALTER TABLE study_participants ADD COLUMN active_discussion_ms INTEGER DEFAULT 0'))
    db.session.commit()


def create_app(test_config=None):
    app = Flask(__name__)
    basedir = os.path.abspath(os.path.dirname(__file__))
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            'DATABASE_URL',
            'sqlite:///' + os.path.join(basedir, 'platform.db'),
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping': True},
        JWT_SECRET_KEY=os.environ.get('JWT_SECRET_KEY', 'dev-secret-change-in-production-now'),
        JWT_ACCESS_TOKEN_EXPIRES=86400,
    )
    if test_config:
        app.config.update(test_config)

    CORS(app)
    db.init_app(app)
    JWTManager(app)
    app.register_blueprint(browse_bp)
    api = Api(
        app,
        version='2.0',
        title='知论 PositionEffectPlatform API',
        description='在线讨论实验平台后端接口',
        doc='/docs',
    )
    api.add_namespace(topics_ns, path='/api/topics')
    api.add_namespace(comments_ns, path='/api/topics')
    api.add_namespace(reactions_ns, path='/api/comments')
    api.add_namespace(experiment_ns, path='/api/experiment')
    api.add_namespace(auth_ns, path='/api/auth')
    api.add_namespace(admin_ns, path='/api/auth/admin')
    api.add_namespace(agent_ns, path='/api/agent')
    api.add_namespace(questionnaire_ns, path='/api/questionnaire')
    api.add_namespace(study_ns, path='/api/study')
    api.add_namespace(study_admin_ns, path='/api/study/admin')

    @api.route('/hello')
    class HelloWorld(Resource):
        def get(self):
            return {'message': 'Hello, PositionEffectPlatform!'}

    with app.app_context():
        db.create_all()
        ensure_legacy_schema()
    return app


app = create_app()


if __name__ == '__main__':
    app.run(debug=True, port=8000)
