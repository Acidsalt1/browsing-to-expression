"""启动辅助命令：使用脚本文件避免Windows PowerShell 5.1重写python -c引号。"""
import argparse
import os
from pathlib import Path
import secrets


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['init-secret', 'init-demo'])
    parser.add_argument('path', nargs='?')
    args = parser.parse_args()
    if args.action == 'init-secret':
        if not args.path:
            parser.error('init-secret requires an output path')
        target = Path(args.path)
        # 排他创建：保留已有密钥，不让重复启动使旧会话失效。
        try:
            with target.open('x', encoding='utf-8') as output:
                output.write(secrets.token_hex(32))
        except FileExistsError:
            if len(target.read_text(encoding='utf-8').strip()) < 32:
                raise SystemExit('Existing JWT key is invalid; it was not overwritten.')
        print('JWT key ready.')
    else:
        from app import app
        from browse.api import BrowseRecord, config, put
        from manage_browse import seed_demo
        with app.app_context():
            if BrowseRecord.query.filter_by(kind='post').count() == 0:
                seed_demo()
                print('20 demo posts initialized.')
            else:
                print('Existing materials preserved.')
            settings=config()
            if settings['post_count']!=60:
                from models import db
                settings['post_count']=60
                put('browse-config','config',settings)
                db.session.commit()
            print('Browse count configured: 60 (15 formal posts per domain required).')


if __name__ == '__main__':
    main()
