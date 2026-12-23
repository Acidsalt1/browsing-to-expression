"""导入完整的60条材料；验证通过后一次提交，保留历史会话。"""
import argparse
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from PIL import Image
from app import app
from models import db
from browse.api import BrowseRecord, put, config
from browse.questions import DOMAINS


def load_materials(path):
    posts=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(posts,list) or len(posts)!=60 or len({p['id'] for p in posts})!=60:
        raise ValueError('材料必须为60条且ID不能重复')
    for domain in DOMAINS:
        if sum(p.get('domain')==domain for p in posts)!=15:
            raise ValueError('每个领域必须恰好15条：'+domain)
    folder=Path(__file__).resolve().parent/'uploads/browse'
    for post in posts:
        if not post.get('title') or not post.get('comments'):
            raise ValueError('帖子缺少标题或评论：'+post['id'])
        if not 1<=len(post.get('images',[]))<=20:
            raise ValueError('帖子图片数量必须为1—20张：'+post['id'])
        for url in post['images']:
            prefix='/api/browse/media/'
            if not url.startswith(prefix):
                raise ValueError('材料图片应为本地已下载图片')
            name=url[len(prefix):]
            if Path(name).name!=name or '/' in name or '\\' in name:
                raise ValueError('图片文件名无效')
            image_path=folder/name
            if not image_path.is_file():
                raise ValueError('缺少图片，请合并完整的backend文件夹：'+name)
            with Image.open(image_path) as image:
                image.verify()
    return posts


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('file',nargs='?',default=str(Path(__file__).resolve().parent.parent/'materials_60.json'))
    parser.add_argument('--formal',action='store_true')
    args=parser.parse_args()
    posts=load_materials(Path(args.file))
    is_test=not args.formal
    with app.app_context():
        database=db.engine.url.database
        if db.engine.url.drivername.startswith('sqlite') and database and database!=':memory:' and Path(database).is_file():
            backup=Path(__file__).resolve().parent/'backups'/('before_material_import_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.db')
            backup.parent.mkdir(parents=True,exist_ok=True)
            with sqlite3.connect(database) as original,sqlite3.connect(str(backup)) as destination:
                original.backup(destination)
            print('Database backup saved: '+str(backup))
        ids={p['id'] for p in posts}
        for r in BrowseRecord.query.filter_by(kind='post').all():
            if r.id not in ids and bool(r.data.get('is_test'))==is_test:
                r.data={**r.data,'active':False}
        for p in posts:
            put(p['id'],'post',{**p,'is_test':is_test,'active':True})
        cfg=config()
        cfg['post_count']=60
        cfg['mode']='formal' if args.formal else 'test'
        cfg['material_release']='collected-60-v1'
        put('browse-config','config',cfg)
        db.session.commit()
    print('Imported 60 posts: 15 in each domain; mode='+('formal' if args.formal else 'test'))
    print('Existing participant snapshots and responses preserved.')


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,OSError) as error:
        raise SystemExit(str(error))
