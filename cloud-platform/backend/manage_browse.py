"""研究者初始化与演示材料；不自动创建默认密码。"""
import argparse
import getpass
import os
from html import escape
from app import app
from models import db
from models.user import User
from browse.api import put, now

DEMO = [
 ('日常生活','把周末留给公园','不用安排很满，找一条树荫下的小路，走走停停就很好。你更喜欢独自散步，还是约朋友一起？','林间散步','forest'),
 ('日常生活','一杯咖啡的慢时间','忙碌的一周之后，给自己冲一杯咖啡。对你来说，让人放松的是味道，还是这个停下来的过程？','小满日记','coffee'),
 ('学习科技','记笔记，要记多少才刚刚好？','有人喜欢完整记录，有人只写关键词。我最近尝试每读完一章只留三句话，过几天再回看。','纸页之间','book'),
 ('搞笑娱乐','猫的会议：今天也不想上班','猫坐在键盘前，看起来比我还认真。等我走近，它已经把文档改成了一串省略号。','猫咪观察员','cat'),
 ('社会话题','公共空间，留一点安静的位置','在热闹的城市里，安静的公共座位并不总是容易找到。你觉得公园、图书馆和街角，哪里最需要增加休息空间？','城市漫游','city'),
 ('日常生活','窗边的一点绿','植物长得不快，但每天都有一点变化。照顾一盆植物，也是在给日常留下一件小事。','植物朋友','forest'),
 ('学习科技','学习时，你会把手机放在哪里？','我试着把手机放到看不见的地方，专注是否变得更容易了，还要多观察几天。你有什么适合自己的习惯？','学习手记','book'),
 ('搞笑娱乐','当闹钟和被窝开始谈判','闹钟说还有十分钟，被窝说时间只是一个概念。星期一的早晨，谁能赢得最后的决定权？','快乐片场','cat'),
 ('社会话题','你愿意为更少包装改变习惯吗？','购物时经常会遇到层层包装。有时为了保护物品，有时只是好看。你会在便利与减少包装之间怎样选择？','生活议题','city'),
 ('日常生活','做一顿只属于自己的晚饭','切菜、开火、等水烧开。简单的一餐也可以很认真。一个人吃饭时，你通常会怎样安排？','饭点记录','coffee'),
 ('学习科技','纸书与电子书，各有舒服的时刻','通勤时带电子书很方便，周末坐下来又喜欢翻纸页。你会根据场景选择，还是一直偏爱一种方式？','阅读角落','book'),
 ('搞笑娱乐','宠物听得懂“等一下”吗？','每次说等一下，它就用更认真的眼神看着我。这种沉默的催促，往往比闹钟有效。','毛茸茸电台','cat'),
 ('社会话题','步行十分钟能到哪里？','住处附近如果有菜市场、公园和图书馆，日常可能会很不一样。你最希望步行范围里增加什么？','街区笔记','city'),
 ('日常生活','不赶路的时候，抬头看看天空','同一条路，每天的光线都不同。今天回家的路上，你有没有注意到一处平时错过的风景？','晚风来信','forest'),
 ('学习科技','一个问题，先自己想还是先查资料？','快速检索很方便，先想一会儿也可能发现自己卡在哪里。你通常会怎样开始解决一个新问题？','好奇实验室','book'),
 ('搞笑娱乐','相册里最舍不得删的废片','模糊的抓拍、奇怪的角度，有些照片不够好看，却让人一看到就想笑。你的相册里也有这样的照片吗？','日常放映室','cat'),
 ('社会话题','排队时，你在意什么？','等候时间、信息提示、能否临时离开，都会影响排队的感受。你遇到过哪些让等待更舒服的设计？','观察生活','city'),
 ('日常生活','周末，去一个没去过的小店','不用走很远，换一条街也可能有新发现。比起熟悉的选择，你会偶尔尝试没有计划的探索吗？','巷口旅人','coffee'),
 ('学习科技','学会一件事，怎样判断自己真的懂了？','能复述、能做题、能给别人讲清楚，可能是不同程度的理解。你最常用哪种方式检查自己？','知识小站','book'),
 ('社会话题','线上的讨论，怎样更容易加入？','有的讨论让人很想补充一句，有的讨论看完就想离开。你会注意表达方式、已有观点，还是别的因素？','讨论现场','city')]


def cover(scene,index):
    # 自制矢量插画，仅供流程演示；正式材料由研究团队上传。
    colors=[('#e8f1ea','#436b53','#adc9b3'),('#f2e8df','#845c43','#d9b697'),('#e9edf7','#536686','#adbdd9'),('#f6e8e4','#9a665b','#e4bbb0'),('#e8eef1','#4d6e7c','#b3cad3')]
    bg,ink,soft=colors[index%len(colors)]
    common=f'<rect width="600" height="760" fill="{bg}"/><circle cx="485" cy="145" r="75" fill="{soft}" opacity=".55"/>'
    if scene=='forest':
        art=f'<path d="M0 460Q160 350 330 480T600 410V760H0" fill="{soft}"/><path d="M310 760Q220 600 350 490" fill="none" stroke="{bg}" stroke-width="70"/>'
        for x,y,s in [(100,270,1),(430,350,.8),(215,200,.7)]:
            art+=f'<g transform="translate({x},{y}) scale({s})"><path d="M0 0V310" stroke="{ink}" stroke-width="12"/><ellipse cy="20" rx="78" ry="130" fill="{ink}"/><path d="M0-70V100" stroke="{soft}" stroke-width="3"/></g>'
    elif scene=='coffee':
        art=f'<ellipse cx="295" cy="550" rx="205" ry="57" fill="{soft}"/><path d="M395 320h35a65 65 0 0 1 0 130h-35" fill="none" stroke="{ink}" stroke-width="23"/><path d="M140 315h260v135q0 95-130 95t-130-95Z" fill="{ink}"/><ellipse cx="270" cy="315" rx="130" ry="28" fill="{soft}"/><path d="M225 220q-35-35 0-70m80 70q-35-35 0-70" fill="none" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>'
    elif scene=='book':
        art=f'<rect x="100" y="230" width="350" height="310" rx="15" fill="{ink}" transform="rotate(-8 275 385)"/><path d="M135 255q90-35 170 5 75-40 160-10v290q-90-35-160 0-80-35-170-5Z" fill="white"/><path d="M305 260v280" stroke="{soft}" stroke-width="5"/>'
        for y in range(310,490,35):
            art+=f'<path d="M165 {y}h105m65 0h95" stroke="{soft}" stroke-width="7"/>'
    elif scene=='cat':
        art=f'<ellipse cx="300" cy="580" rx="180" ry="35" fill="{soft}"/><ellipse cx="300" cy="470" rx="125" ry="130" fill="{ink}"/><path d="m175 290 10-110 90 70h50l90-70 10 110v80q0 100-125 100T175 370Z" fill="{ink}"/><circle cx="250" cy="335" r="14" fill="{bg}"/><circle cx="350" cy="335" r="14" fill="{bg}"/><path d="m285 370 15 15 15-15m-15 15v25m-75-40-65-10m65 35-65 10m215-35 65-10m-65 35 65 10" fill="none" stroke="{soft}" stroke-width="6" stroke-linecap="round"/>'
    else:
        art=f'<path d="M0 620H600V760H0" fill="{soft}"/>'
        for x,h in [(55,270),(195,390),(355,300),(485,210)]:
            art+=f'<rect x="{x}" y="{620-h}" width="110" height="{h}" rx="5" fill="{ink}"/>'
            for y in range(650-h,580,45):
                art+=f'<path d="M{x+22} {y}h20m25 0h20" stroke="{bg}" stroke-width="14"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="600" height="760" viewBox="0 0 600 760">{common}{art}<text x="40" y="710" fill="{ink}" font-family="sans-serif" font-size="16" letter-spacing="5">ZHILUN · EVERYDAY</text></svg>'


def seed_demo():
    folder=os.path.join(app.root_path,'uploads','browse')
    os.makedirs(folder,exist_ok=True)
    for i,(domain,title,content,author,scene) in enumerate(DEMO):
        filename=f'demo-{i+1}.svg'
        with open(os.path.join(folder,filename),'w',encoding='utf-8') as f:
            f.write(cover(scene,i))
        put('demo-'+str(i+1),'post',dict(id='demo-'+str(i+1),title=title,content=content,domain=domain,author=author,
            images=['/api/browse/media/'+filename],comments=[dict(author='路过的朋友',content='每个人的习惯可能不太一样，想看看大家怎么说。'),dict(author='日常记录者',content='我也遇到过类似的情况。')],like_count=0,comment_count=2,active=True,is_test=True,material_version='demo-illustrated-v2',updated_at=now()))
    db.session.commit()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['seed-demo','create-researcher'])
    args=parser.parse_args()
    with app.app_context():
        if args.action=='seed-demo':
            seed_demo()
            print('已导入20条测试图文材料；不会用于正式模式。')
        else:
            name=input('研究者用户名：').strip()
            if not name or User.query.filter_by(username=name).first():
                raise SystemExit('用户名为空或已经存在')
            password=getpass.getpass('研究者密码（至少10位）：')
            if len(password)<10 or password!=getpass.getpass('再次输入密码：'):
                raise SystemExit('密码不足10位或两次不一致')
            user=User(username=name,role='researcher')
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            print('研究者账号已创建。')
