"""云端入口：新数据库、持久化图片、首次初始化，不迁移本地参与记录。"""
import os,json,zipfile,shutil
from pathlib import Path
base=Path(__file__).resolve().parent.parent
data=Path(os.environ.get('DATA_DIR','/data')).resolve();data.mkdir(parents=True,exist_ok=True)
secret=os.environ.get('JWT_SECRET_KEY','')
if len(secret)<32:raise RuntimeError('JWT_SECRET_KEY must be a persistent random value of at least 32 characters')
username=os.environ.get('ADMIN_USERNAME','researcher');password=os.environ.get('ADMIN_PASSWORD','')
if len(password)<12:raise RuntimeError('ADMIN_PASSWORD must contain at least 12 characters')
os.environ['DATABASE_URL']='sqlite:///'+(data/'platform.db').as_posix()
uploads=data/'uploads';(uploads/'browse').mkdir(parents=True,exist_ok=True)
os.environ['BROWSE_MEDIA_ROOT']=str(uploads/'browse')
for bundle in sorted((base/'material_bundles').glob('*.zip')):
 with zipfile.ZipFile(bundle) as z:
  for name in z.namelist():
   if Path(name).name!=name:raise RuntimeError('Invalid image bundle')
   dest=uploads/'browse'/name
   if not dest.exists():dest.write_bytes(z.read(name))
from run_local import app as application
from models import db
from models.user import User
from browse.api import BrowseRecord,put,config
with application.app_context():
 if not User.query.filter_by(username=username).first():
  user=User(username=username,role='researcher',is_active=True);user.set_password(password);db.session.add(user)
 if not BrowseRecord.query.filter_by(kind='post').count():
  posts=json.loads((base/'materials_60.json').read_text(encoding='utf-8-sig'))
  for post in posts:put(post['id'],'post',{**post,'is_test':True,'active':True})
  cfg=config();cfg.update(enabled=False,mode='test',post_count=60,round_id='cloud-trial-1');put('browse-config','config',cfg)
 db.session.commit()
@application.get('/healthz')
def health():
 db.session.execute(db.text('SELECT 1'))
 return {'status':'ok','questionnaire_version':config()['questionnaire_version']}
