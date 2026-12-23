"""本地一体化预览：预构建前端和API同源，不需要启动Node。"""
import os
from flask import send_from_directory, abort
from app import app

DIST=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','frontend','dist'))


@app.route('/<path:path>')
def frontend(path=''):
    if path.startswith(('api/','docs/')):
        abort(404)
    if path and os.path.isfile(os.path.join(DIST,path)):
        return send_from_directory(DIST,path)
    return send_from_directory(DIST,'index.html')


# Flask-RESTX已经为根路径注册root端点，替换其默认404处理。
app.view_functions['root'] = frontend


if __name__=='__main__':
    app.run(host=os.environ.get('HOST','127.0.0.1'),port=int(os.environ.get('PORT','8000')),debug=False)
