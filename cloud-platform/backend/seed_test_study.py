"""导入明确标记的测试议题和测试评论池；不会生成正式研究材料。"""

import json
from datetime import datetime
from pathlib import Path

from app import app
from models import db
from models.study import StudyComment
from models.topic import Topic


TEST_TITLE = '[测试] 3×3流程演示议题'


def parse_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')).replace(tzinfo=None)


def seed():
    sample_path = Path(__file__).resolve().parent.parent / 'sample_data' / 'test_comment_pool.json'
    items = json.loads(sample_path.read_text(encoding='utf-8'))
    with app.app_context():
        topic = Topic.query.filter_by(title=TEST_TITLE).first()
        if topic is None:
            topic = Topic(
                title=TEST_TITLE,
                description='本议题及其评论均为功能测试占位材料，不可用于正式研究。',
                domain='test',
                stance_anchor='neutral',
            )
            db.session.add(topic)
            db.session.flush()
        if StudyComment.query.filter_by(topic_id=topic.id).count():
            print(f'测试数据已存在：topic_id={topic.id}')
            return

        source_map = {}
        pending = []
        for item in sorted(items, key=lambda value: (value.get('parent_id') is not None, value['normal_rank'])):
            comment = StudyComment(
                topic_id=topic.id,
                source_comment_id=item['comment_id'],
                stance=item['stance'],
                argument_category=item.get('argument_category', ''),
                civility_score=item.get('civility_score'),
                deliberative_quality_score=item.get('deliberative_quality_score'),
                text_length=item.get('text_length') or len(item['content']),
                fixed_like_count=item['fixed_like_count'],
                fixed_timestamp=parse_time(item['fixed_timestamp']),
                normal_rank=item['normal_rank'],
                author_name=item['author_name'],
                content=item['content'],
                material_set='test',
                is_test=True,
            )
            db.session.add(comment)
            db.session.flush()
            source_map[item['comment_id']] = comment
            pending.append((comment, item.get('parent_id')))
        for comment, parent_source_id in pending:
            if parent_source_id:
                comment.parent_id = source_map[parent_source_id].id
        db.session.commit()
        print(f'已导入测试数据：topic_id={topic.id}, comments={len(items)}')


if __name__ == '__main__':
    seed()
