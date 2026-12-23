import json
from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity

from models import db
from models.questionnaire import QuestionnaireResponse
from models.topic import Topic
from services.experiment_access import get_user_condition

ns = Namespace('questionnaire', description='实验问卷')

questionnaire_model = ns.model('QuestionnaireSubmit', {
    'answers': fields.Raw(required=True, description='问卷答案 JSON'),
})


@ns.route('/topic/<int:topic_id>/submit')
class QuestionnaireSubmit(Resource):
    @jwt_required()
    @ns.expect(questionnaire_model)
    def post(self, topic_id):
        """提交实验结束问卷。真人前端和 Agent 平台都走同一接口。"""
        Topic.query.get_or_404(topic_id, description='话题不存在')
        user_id = int(get_jwt_identity())
        data = request.get_json() or {}
        answers = data.get('answers')
        if answers is None:
            return {'error': 'answers 不能为空'}, 400

        condition_id, _ = get_user_condition(user_id, topic_id)
        response = QuestionnaireResponse(
            topic_id=topic_id,
            user_id=user_id,
            condition_id=condition_id,
            payload=json.dumps(answers, ensure_ascii=False),
        )
        db.session.add(response)
        db.session.commit()
        return {'message': '问卷已提交', 'response': response.to_dict()}, 201
