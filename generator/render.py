import json, subprocess, sys, os, html, re
HERE=os.path.dirname(os.path.abspath(__file__))
HEAD="""<html><head><meta charset="utf-8"><style>
@font-face{font-family:'Jua';src:url('file://{HERE}/fonts/Jua-Regular.ttf')}
@font-face{font-family:'Gaegu';src:url('file://{HERE}/fonts/Gaegu-Bold.ttf')}
@font-face{font-family:'NK';src:url('file://{HERE}/fonts/NotoSansKR.ttf');font-weight:100 900}
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;overflow:hidden;position:relative;font-family:'NK';word-break:keep-all}
.sample{position:absolute;top:10px;left:50%;transform:translateX(-50%);font-size:22px;color:#ef4444;background:#fff;padding:0 10px;border-radius:6px;font-weight:700;z-index:9}
.foot{position:absolute;bottom:0;left:0;right:0;height:110px;display:flex;justify-content:space-between;align-items:center;padding:0 54px;font-size:30px;color:#6b7280}
{CSS}</style></head><body>{LABEL}
<div class="foot" style="{FS}"><span>출처: {SRC}</span><span>@nyunyu.news · {PAGE} →</span></div>
<script src="file://{HERE}/common.js"></script></body></html>"""
Y,B,P,G='#ffd43b','#8fd3ff','#ffb3c7','#a8e6a1'
# 카드 분위기(mood)별로 쓸 수 있는 표정. 슬픈 뉴스에는 웃는 얼굴이 절대 나오지 않게 여기서 막는다.
#  bright : 가볍거나 좋은 소식 (모든 표정 가능)
#  serious: 무거운 정치·안보·경제 악재 등 (웃는 얼굴 금지 → neutral)
#  sad    : 사망·부상·재난·사고·범죄 피해 (sad/sorry/neutral만 → 그 외는 sorry)
MOODS={'bright':(None,'happy'),
       'serious':({'neutral','curious','shock','sad','sorry'},'neutral'),
       'sad':({'sad','sorry','neutral'},'sorry')}
MOOD='bright'
def face(f=None):
    allowed,default=MOODS[MOOD]
    if not f: return default
    return f if allowed is None or f in allowed else default
def M(c,f,s): return f'<span data-m="{c},{face(f)},{s}"></span>'

def fourcut(d):
    css="""body{background:#fff6d9;font-family:'Jua';background-image:radial-gradient(#f3d98b 2px,transparent 2px);background-size:22px 22px}
.top{height:200px;padding:30px 50px 0;display:flex;align-items:center;gap:22px}
.badge{background:#ff5a5f;color:#fff;font-size:38px;padding:10px 24px;border:5px solid #222;border-radius:18px;transform:rotate(-4deg);box-shadow:5px 5px 0 #222;flex:none}
.title{font-size:58px;color:#222;line-height:1.1}
.grid{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:22px;padding:0 44px;height:1030px}
.p{border:6px solid #222;border-radius:14px;position:relative;overflow:hidden;box-shadow:7px 7px 0 #222}
.bub{position:absolute;top:50px;left:30px;right:30px;background:#fff;border:5px solid #222;border-radius:32px;padding:16px 24px;font-size:38px;line-height:1.3;color:#222}
.big{font-size:90px;color:#1d4ed8;-webkit-text-stroke:3px #222;position:absolute;top:220px;right:30px}
.m{position:absolute;bottom:-10px;left:30px}.m2{position:absolute;bottom:-10px;right:20px}
.cap{position:absolute;top:10px;left:12px;background:#222;color:#fff;font-size:26px;padding:2px 12px;border-radius:8px;z-index:2}"""
    bg=['#fff','#d8f0ff','#ffe3ec','#e4f7d8']
    cells=''
    for i,p in enumerate(d['panels']):
        cells+=f'<div class="p" style="background:{bg[i]}"><div class="cap">{i+1}</div><div class="bub">{p["text"]}</div>'
        if p.get('big'): cells+=f'<div class="big">{p["big"]}</div>'
        cells+=f'<div class="m">{M(Y,p.get("face"),230)}</div>'
        if p.get('friend'): cells+=f'<div class="m2">{M(B,p["friend"],190)}</div>'
        cells+='</div>'
    return css,f'<div class="top"><div class="badge">{d["slot"]}</div><div class="title">{d["title"]}</div></div><div class="grid">{cells}</div>'

def chat(d):
    css=""".bg{position:absolute;inset:0;background:#c9d8e8}
.bar{position:relative;height:150px;background:#a9bdd3;display:flex;align-items:center;padding:0 50px;gap:20px;font-size:44px;font-weight:800;color:#1f2937}
.wrap{position:relative;padding:36px 46px}
.date{text-align:center;margin:0 auto 30px;background:#0000001f;color:#fff;font-size:28px;padding:8px 26px;border-radius:30px;width:max-content}
.row{display:flex;gap:18px;margin-bottom:24px;align-items:flex-start}.row.me{flex-direction:row-reverse}
.av{width:100px;height:100px;flex:none;background:#fff;border-radius:34px;display:flex;align-items:center;justify-content:center}
.name{font-size:28px;color:#374151;margin-bottom:8px}
.msg{background:#fff;border-radius:6px 30px 30px 30px;padding:20px 30px;font-size:41px;line-height:1.45;max-width:720px;font-weight:500;color:#111}
.me .msg{background:#ffe066;border-radius:30px 6px 30px 30px}.msg b{font-weight:900}
.emo{font-size:140px;line-height:1}"""
    rows=''; prev=None
    for m in d['msgs']:
        me=m['who']=='friend'
        av=M(B if me else Y,m.get('face'),96) if prev!=m['who'] else ''
        vis='' if av else 'style="visibility:hidden"'
        name='<div class="name">뉴뉴 (뉴스봇)</div>' if (not me and prev is None) else ''
        body=f'<div class="emo">{m["emoji"]}</div>' if 'emoji' in m else f'<div class="msg">{m["text"]}</div>'
        rows+=f'<div class="row {"me" if me else ""}"><div class="av" {vis}>{av}</div><div>{name}{body}</div></div>'
        prev=m['who']
    return css,f'<div class="bg"></div><div class="bar">{M(Y,None,90)}오늘의 뉴스방</div><div class="wrap"><div class="date">{d["slot"]}</div>{rows}</div>'

def meme(d):
    css="""body{background:#111;color:#fff;font-family:'Jua'}
.head{padding:70px 60px 0;text-align:center}.tag{display:inline-block;background:#ff5a5f;font-size:36px;padding:8px 24px;border-radius:12px}
.h{font-size:88px;line-height:1.15;margin-top:30px}.h span{color:#7cd4ff}
.scene{margin:40px 60px 0;height:600px;border-radius:30px;position:relative;overflow:hidden;border:6px solid #fff;display:flex;align-items:flex-end;justify-content:center}
.props{position:absolute;top:30px;left:40px;font-size:110px}
.cap{position:absolute;top:30px;right:40px;background:#fff;color:#111;border:5px solid #111;border-radius:30px;padding:12px 24px;font-size:44px;transform:rotate(4deg)}
.sub{margin:40px 70px 0;font-family:'NK';font-size:40px;line-height:1.55;color:#d1d5db;text-align:center}.sub b{color:#fff;font-weight:900}
.foot{color:#9ca3af}"""
    return css,f'<div class="head"><div class="tag">{d["slot"]}</div><div class="h">{d["h1"]}<br><span>{d["h2"]}</span></div></div><div class="scene" style="background:{d["sky"]}"><div class="props">{d["props"]}</div><div class="cap">{d["cap"]}</div><div style="margin-bottom:-20px">{M(Y,d.get("face"),380)}</div></div><div class="sub">{d["sub"]}</div>'

def anchor(d):
    css="""body{background:#0b1a33;color:#fff}
.tv{position:absolute;top:70px;left:50px;right:50px;height:820px;background:linear-gradient(135deg,#1e3a8a,#0f172a);border:10px solid #e5e7eb;border-radius:36px;overflow:hidden}
.live{position:absolute;top:30px;left:30px;background:#ef4444;font-family:'Jua';font-size:38px;padding:6px 20px;border-radius:10px}
.live:before{content:'● '}
.screen{position:absolute;top:110px;right:40px;width:420px;height:300px;background:#fff;border-radius:20px;color:#111;display:flex;flex-direction:column;align-items:center;justify-content:center;font-family:'Jua'}
.screen .e{font-size:140px;line-height:1}.screen .t{font-size:44px}
.desk{position:absolute;bottom:0;left:0;right:0;height:170px;background:#334155;border-top:8px solid #94a3b8}
.anc{position:absolute;bottom:90px;left:70px}
.tie{position:absolute;bottom:140px;left:220px;font-size:70px}
.ticker{position:absolute;top:910px;left:50px;right:50px;background:#facc15;color:#111;border-radius:16px;padding:22px 34px;font-family:'Jua';font-size:58px;line-height:1.2}
.ticker small{display:block;font-size:32px;color:#7c2d12}
.sub{position:absolute;top:1090px;left:60px;right:60px;font-size:35px;line-height:1.55;color:#cbd5e1}.sub b{color:#fff}
.foot{color:#94a3b8}"""
    return css,f'<div class="tv"><div class="live">LIVE {d["slot"]}</div><div class="screen"><div class="e">{d["icon"]}</div><div class="t">{d["icon_t"]}</div></div><div class="desk"></div><div class="anc">{M(Y,"curious",300)}</div></div><div class="ticker"><small>{d.get("kicker","속보")}</small>{d["headline"]}</div><div class="sub">{d["sub"]}</div>'

def quiz(d):
    css="""body{background:#7c3aed;color:#fff;font-family:'Jua'}
.q{position:absolute;top:70px;left:60px;right:60px;background:#fff;color:#111;border:6px solid #111;border-radius:40px;padding:50px 50px 60px;box-shadow:10px 10px 0 #111}
.q .lab{font-size:40px;color:#7c3aed}.q .t{font-size:70px;line-height:1.25;margin-top:16px}
.ox{position:absolute;top:560px;left:60px;right:60px;display:flex;gap:30px}
.ox div{flex:1;height:230px;border:6px solid #111;border-radius:36px;display:flex;align-items:center;justify-content:center;font-size:170px;box-shadow:8px 8px 0 #111}
.o{background:#22c55e}.x{background:#f1f5f9;color:#ef4444;opacity:.45}
.ans{position:absolute;top:860px;left:60px;right:300px;background:#facc15;color:#111;border:6px solid #111;border-radius:30px;padding:30px 36px;font-family:'NK';font-size:36px;line-height:1.5;font-weight:500}
.ans b{font-weight:900}.ans .k{font-family:'Jua';font-size:46px;display:block;margin-bottom:6px}
.mm{position:absolute;right:30px;top:900px}
.foot{color:#ddd6fe}"""
    return css,f'<div class="q"><div class="lab">{d["slot"]} · O/X 퀴즈</div><div class="t">{d["q"]}</div></div><div class="ox"><div class="{"o" if d["a"]=="O" else "x"}">O</div><div class="{"o" if d["a"]=="X" else "x"}">X</div></div><div class="ans"><span class="k">정답은 {d["a"]}!</span>{d["exp"]}</div><div class="mm">{M(Y,None,260)}</div>'

def number(d):
    css="""body{background:#fef3c7;color:#111;font-family:'Jua'}
.tag{position:absolute;top:80px;left:70px;background:#111;color:#fde047;font-size:36px;padding:8px 24px;border-radius:12px}
.lab{position:absolute;top:170px;left:70px;font-size:56px}
.n{position:absolute;top:240px;left:60px;font-size:290px;line-height:1;color:#ea580c;-webkit-text-stroke:6px #111;letter-spacing:-8px}
.u{font-size:110px;-webkit-text-stroke:3px #111;letter-spacing:0}
.bub{position:absolute;top:620px;left:400px;right:60px;background:#fff;border:5px solid #111;border-radius:36px;padding:26px 32px;font-size:46px;line-height:1.3}
.mm{position:absolute;top:600px;left:60px}
.sub{position:absolute;top:960px;left:70px;right:70px;font-family:'NK';font-size:40px;line-height:1.6}.sub b{font-weight:900;background:linear-gradient(transparent 60%,#fdba74 60%)}"""
    return css,f'<div class="tag">{d["slot"]} · 숫자로 보는 뉴스</div><div class="lab">{d["label"]}</div><div class="n">{d["num"]}<span class="u">{d["unit"]}</span></div><div class="mm">{M(Y,d.get("face"),320)}</div><div class="bub">{d["bubble"]}</div><div class="sub">{d["sub"]}</div>'

def versus(d):
    css="""body{background:#111;font-family:'Jua'}
.top{position:absolute;top:60px;left:0;right:0;text-align:center;color:#fff}
.tag{display:inline-block;background:#facc15;color:#111;font-size:34px;padding:6px 22px;border-radius:12px}
.h{font-size:72px;margin-top:20px;line-height:1.15;padding:0 60px}
.side{position:absolute;top:330px;width:470px;height:600px;border:6px solid #fff;border-radius:30px;padding:30px;text-align:center}
.l{left:50px;background:#2563eb}.r{right:50px;background:#ef4444}
.side .lab{font-size:54px;color:#fff}.side .m{margin:20px auto}
.side .t{font-family:'NK';font-size:36px;line-height:1.5;color:#fff;font-weight:500}.side .t b{font-weight:900}
.vs{position:absolute;top:555px;left:50%;transform:translateX(-50%);width:150px;height:150px;border-radius:50%;background:#facc15;border:6px solid #111;font-size:70px;display:flex;align-items:center;justify-content:center;color:#111}
.sum{position:absolute;top:990px;left:60px;right:60px;color:#e5e7eb;font-family:'NK';font-size:40px;line-height:1.5;text-align:center}.sum b{color:#fff}
.foot{color:#9ca3af}"""
    return css,f'<div class="top"><div class="tag">{d["slot"]} · 비교</div><div class="h">{d["title"]}</div></div><div class="side l"><div class="lab">{d["left"]["label"]}</div><div class="m">{M(Y,d["left"].get("face"),200)}</div><div class="t">{d["left"]["text"]}</div></div><div class="side r"><div class="lab">{d["right"]["label"]}</div><div class="m">{M(B,d["right"].get("face"),200)}</div><div class="t">{d["right"]["text"]}</div></div><div class="vs">VS</div><div class="sum">{d["sum"]}</div>'

def timeline(d):
    css="""body{background:#ecfeff;font-family:'Jua'}
.tag{position:absolute;top:70px;left:70px;background:#0e7490;color:#fff;font-size:34px;padding:6px 22px;border-radius:12px}
.h{position:absolute;top:140px;left:70px;right:70px;font-size:70px;line-height:1.15;color:#083344}
.line{position:absolute;top:360px;bottom:200px;left:150px;width:10px;background:#0e7490;border-radius:5px}
.items{position:absolute;top:350px;left:110px;right:70px}
.it{display:flex;gap:30px;margin-bottom:46px;align-items:flex-start}
.dot{width:90px;height:90px;flex:none;border-radius:50%;background:#fff;border:6px solid #0e7490;display:flex;align-items:center;justify-content:center;font-size:44px}
.it.now .dot{background:#facc15}
.d{font-size:34px;color:#0e7490}.t{font-family:'NK';font-size:38px;line-height:1.45;color:#111;font-weight:500}.t b{font-weight:900}
.mm{position:absolute;right:40px;bottom:130px}"""
    its=''.join(f'<div class="it {"now" if i==len(d["items"])-1 else ""}"><div class="dot">{x["icon"]}</div><div><div class="d">{x["when"]}</div><div class="t">{x["text"]}</div></div></div>' for i,x in enumerate(d["items"]))
    return css,f'<div class="tag">{d["slot"]} · 지금까지 흐름</div><div class="h">{d["title"]}</div><div class="line"></div><div class="items">{its}</div><div class="mm">{M(Y,d.get("face"),210)}</div>'

def diary(d):
    css="""body{background:#fdf6e3;font-family:'Gaegu'}
.paper{position:absolute;top:60px;left:60px;right:60px;bottom:140px;background:#fff;border-radius:16px;box-shadow:6px 8px 0 #e7d8b5;background-image:repeating-linear-gradient(#fff 0 78px,#bfdbfe 78px 81px);padding:40px 60px 0 130px}
.paper:before{content:'';position:absolute;top:0;bottom:0;left:100px;width:4px;background:#fca5a5}
.date{font-size:44px;color:#64748b;height:81px;line-height:81px}
.h{font-family:'Jua';font-size:58px;color:#1e3a8a;height:162px;line-height:81px}
.t{font-size:52px;line-height:81px;color:#334155}.t b{color:#dc2626}
.mm{position:absolute;right:70px;bottom:150px;transform:rotate(-8deg)}
.stamp{position:absolute;left:150px;bottom:190px;border:5px solid #dc2626;color:#dc2626;font-family:'Jua';font-size:36px;padding:6px 18px;border-radius:12px;transform:rotate(-6deg)}
.foot{font-family:'NK'}"""
    return css,f'<div class="paper"><div class="date">{d["date"]} · 뉴뉴의 뉴스 일기</div><div class="h">{d["title"]}</div><div class="t">{d["text"]}</div></div><div class="stamp">{d["slot"]}</div><div class="mm">{M(Y,d.get("face"),220)}</div>'

def push(d):
    css="""body{background:linear-gradient(160deg,#312e81,#7c3aed 60%,#f472b6);font-family:'NK';color:#fff}
.clock{position:absolute;top:80px;left:0;right:0;text-align:center}.clock .tm{font-size:150px;font-weight:300;line-height:1}.clock .dt{font-size:38px;opacity:.85}
.nots{position:absolute;top:420px;left:60px;right:60px}
.n{background:#ffffffe6;color:#111;border-radius:34px;padding:26px 30px;margin-bottom:24px;display:flex;gap:22px}
.ic{width:84px;height:84px;flex:none;border-radius:20px;background:#ffd43b;display:flex;align-items:center;justify-content:center;overflow:hidden}
.ap{font-size:26px;color:#6b7280}.nt{font-size:36px;font-weight:800;margin:2px 0}.nb{font-size:32px;line-height:1.4;color:#374151}
.foot{color:#e9d5ff}"""
    ns=''.join(f'<div class="n"><div class="ic">{M(Y,x.get("face"),80)}</div><div><div class="ap">뉴뉴 · {x["ago"]}</div><div class="nt">{x["title"]}</div><div class="nb">{x["body"]}</div></div></div>' for x in d["notes"])
    return css,f'<div class="clock"><div class="tm">{d["time"]}</div><div class="dt">{d["date"]} · {d["slot"]}</div></div><div class="nots">{ns}</div>'

def forecast(d):
    css="""body{background:linear-gradient(#bae6fd,#e0f2fe);font-family:'Jua'}
.tag{position:absolute;top:70px;left:70px;background:#0369a1;color:#fff;font-size:34px;padding:6px 22px;border-radius:12px}
.h{position:absolute;top:140px;left:70px;right:70px;font-size:66px;line-height:1.15;color:#0c4a6e}
.board{position:absolute;top:340px;left:60px;right:60px;background:#fff;border:6px solid #0c4a6e;border-radius:30px;padding:30px 40px}
.row{display:flex;align-items:center;gap:26px;padding:18px 0;border-bottom:3px dashed #bae6fd}.row:last-child{border:none}
.ic{font-size:90px;width:110px;text-align:center}.who{font-size:44px;color:#0c4a6e;width:230px}
.why{font-family:'NK';font-size:34px;line-height:1.4;color:#334155;flex:1}.why b{font-weight:900;color:#111}
.mm{position:absolute;right:50px;bottom:120px}
.cap{position:absolute;left:70px;bottom:150px;font-size:44px;color:#0c4a6e;background:#fff;border:5px solid #0c4a6e;border-radius:30px;padding:14px 26px}"""
    rows=''.join(f'<div class="row"><div class="ic">{x["icon"]}</div><div class="who">{x["who"]}</div><div class="why">{x["why"]}</div></div>' for x in d["rows"])
    return css,f'<div class="tag">{d["slot"]} · 뉴스 일기예보</div><div class="h">{d["title"]}</div><div class="board">{rows}</div><div class="cap">{d["cap"]}</div><div class="mm">{M(Y,d.get("face"),230)}</div>'

def receipt(d):
    css="""body{background:#334155;font-family:'NK'}
.r{position:absolute;top:70px;left:130px;right:130px;bottom:150px;background:#fff;padding:50px 50px;clip-path:polygon(0 0,100% 0,100% 97%,95% 100%,90% 97%,85% 100%,80% 97%,75% 100%,70% 97%,65% 100%,60% 97%,55% 100%,50% 97%,45% 100%,40% 97%,35% 100%,30% 97%,25% 100%,20% 97%,15% 100%,10% 97%,5% 100%,0 97%)}
.st{text-align:center;font-family:'Jua';font-size:60px}.sub{text-align:center;font-size:30px;color:#6b7280;margin-top:6px}
.hr{border-top:4px dashed #9ca3af;margin:26px 0}
.it{display:flex;justify-content:space-between;font-size:44px;margin:30px 0}.it .p{font-weight:800}.it .up{color:#dc2626}
.tot{display:flex;justify-content:space-between;font-family:'Jua';font-size:58px}
.note{font-size:36px;color:#4b5563;line-height:1.55;margin-top:30px}.note b{color:#111}
.mm{position:absolute;right:40px;bottom:130px;transform:rotate(8deg)}
.foot{color:#cbd5e1}"""
    its=''.join(f'<div class="it"><span>{x["name"]}</span><span class="p">{x["price"]} <span class="up">{x.get("chg","")}</span></span></div>' for x in d["items"])
    return css,f'<div class="r"><div class="st">{d["title"]}</div><div class="sub">{d["slot"]} · 뉴뉴 영수증</div><div class="hr"></div>{its}<div class="hr"></div><div class="tot"><span>{d["total_label"]}</span><span>{d["total"]}</span></div><div class="note">{d["note"]}</div></div><div class="mm">{M(Y,d.get("face"),230)}</div>'

def search(d):
    css="""body{background:#f8fafc;font-family:'NK'}
.tag{position:absolute;top:70px;left:70px;font-family:'Jua';background:#16a34a;color:#fff;font-size:34px;padding:6px 22px;border-radius:12px}
.bar{position:absolute;top:150px;left:60px;right:60px;height:130px;background:#fff;border:6px solid #16a34a;border-radius:70px;display:flex;align-items:center;padding:0 40px;font-size:52px;font-weight:800;gap:20px;box-shadow:0 10px 0 #bbf7d0}
.bar .q{flex:1}.bar .g{font-size:56px}
.sg{position:absolute;top:330px;left:110px;right:110px;background:#fff;border-radius:20px;padding:20px 34px;box-shadow:0 6px 20px #0001}
.sg div{font-size:44px;color:#475569;padding:16px 0}.sg div b{color:#111}
.ans{position:absolute;top:760px;left:60px;right:300px;background:#dcfce7;border:5px solid #16a34a;border-radius:30px;padding:36px 40px;font-size:44px;line-height:1.55}
.ans .k{font-family:'Jua';font-size:54px;color:#15803d;display:block;margin-bottom:6px}.ans b{font-weight:900}
.mm{position:absolute;right:30px;top:860px}"""
    sg=''.join(f'<div>🔍 {x}</div>' for x in d["suggest"])
    return css,f'<div class="tag">{d["slot"]} · 지금 다들 검색 중</div><div class="bar"><span class="q">{d["query"]}</span><span class="g">🔍</span></div><div class="sg">{sg}</div><div class="ans"><span class="k">왜 화제야?</span>{d["answer"]}</div><div class="mm">{M(Y,d.get("face"),260)}</div>'

def postit(d):
    css="""body{background:#78350f;background-image:radial-gradient(#92400e 3px,transparent 3px);background-size:30px 30px;font-family:'Gaegu'}
.h{position:absolute;top:60px;left:60px;right:60px;background:#fff;border-radius:14px;padding:24px 36px;font-family:'Jua';font-size:56px;color:#111;box-shadow:6px 6px 0 #0004}
.h small{display:block;font-size:30px;color:#b45309}
.n{position:absolute;width:440px;height:400px;padding:50px 34px 30px;font-size:50px;line-height:1.3;color:#1f2937;box-shadow:6px 8px 0 #0004}
.n:before{content:'';position:absolute;top:-16px;left:50%;width:120px;height:40px;margin-left:-60px;background:#fff8;transform:rotate(-3deg)}
.n b{font-family:'Jua';font-weight:normal;color:#b91c1c}
.mm{position:absolute;right:60px;bottom:120px}
.foot{color:#fde68a;font-family:'NK'}"""
    pos=[('70px','300px','-3deg','#fef08a'),('560px','330px','2deg','#bbf7d0'),('90px','760px','2deg','#fbcfe8')]
    ns=''.join(f'<div class="n" style="left:{l};top:{t};transform:rotate({r});background:{c}">{x}</div>' for x,(l,t,r,c) in zip(d["notes"],pos))
    return css,f'<div class="h"><small>{d["slot"]} · 딱 3가지만 기억해</small>{d["title"]}</div>{ns}<div class="mm">{M(Y,d.get("face"),260)}</div>'

def qna(d):
    css="""body{background:#fff1f2;font-family:'NK'}
.tag{position:absolute;top:70px;left:70px;font-family:'Jua';background:#e11d48;color:#fff;font-size:34px;padding:6px 22px;border-radius:12px}
.h{position:absolute;top:140px;left:70px;right:70px;font-family:'Jua';font-size:64px;line-height:1.15;color:#881337}
.qa{position:absolute;top:300px;left:60px;right:60px}
.q{display:flex;gap:18px;align-items:center;font-family:'Jua';font-size:54px;color:#881337;margin-top:40px}
.q span{background:#e11d48;color:#fff;border-radius:50%;width:84px;height:84px;display:flex;align-items:center;justify-content:center;flex:none;font-size:38px}
.a{display:flex;gap:16px;align-items:flex-start;margin-top:12px}
.a .av{flex:none;width:84px}.a .t{background:#fff;border:4px solid #fecdd3;border-radius:6px 26px 26px 26px;padding:22px 30px;font-size:42px;line-height:1.5}.a .t b{font-weight:900}"""
    qa=''.join(f'<div class="q"><span>Q</span>{x["q"]}</div><div class="a"><div class="av">{M(Y,x.get("face"),84)}</div><div class="t">{x["a"]}</div></div>' for x in d["items"])
    return css,f'<div class="tag">{d["slot"]} · 뉴뉴에게 물어봐</div><div class="h">{d["title"]}</div><div class="qa">{qa}</div>'

# 12/21 사용자 요청: 카드에 "👉 나한테는: …" 문구를 넣지 않는다. cards.json에 남아 있어도 렌더 전에 지운다.
NAHANTE=re.compile(r'\s*(?:<br>\s*)*👉\s*나한테는\s*:?[^<]*(?:<br>)?')
def strip_nahante(v):
    if isinstance(v,str): return NAHANTE.sub('',v).rstrip()
    if isinstance(v,list): return [strip_nahante(x) for x in v]
    if isinstance(v,dict): return {k:strip_nahante(x) for k,x in v.items()}
    return v

STYLES=dict(fourcut=fourcut,chat=chat,meme=meme,anchor=anchor,quiz=quiz,number=number,timeline=timeline,diary=diary,push=push,forecast=forecast,receipt=receipt,search=search,postit=postit,qna=qna)
def render(d,out):
    global MOOD
    if d.get('mood') not in MOODS:
        sys.exit(f"{d.get('file')}: mood 필드가 필요해요 (bright / serious / sad 중 하나)")
    MOOD=d['mood']
    d=strip_nahante(d)
    css,body=STYLES[d['style']](d)
    h=HEAD.replace('{CSS}',css).replace('{FS}',d.get('footstyle','')).replace('{SRC}',d['source']).replace('{PAGE}',d['page']).replace('{HERE}',HERE).replace('{LABEL}',('<div class="sample">'+d['watermark']+'</div>') if d.get('watermark') else '').replace('</div>{BODY}','')
    if d.get('term'):  # 📖 용어·배경 설명 상자 (12/17 사용자 요청: 카드 안에 설명 더 넣기)
        t=d['term']; S=0.84
        h=h.replace('</style>',{'chat':'body{background:#c9d8e8}'}.get(d['style'],'')+'</style>',1)  # 줄어든 카드 옆 여백 색 맞춤
        body=(f'<div style="position:absolute;left:0;top:0;width:1080px;height:1350px;transform:scale({S});transform-origin:50% 0">{body}</div>'
              f'<div style="position:absolute;left:44px;right:44px;bottom:112px;height:{int(1240*(1-S))-22}px;background:#fffdf3;border:5px solid #222;border-radius:26px;box-shadow:6px 6px 0 #222;padding:16px 30px;display:flex;flex-direction:column;justify-content:center;font-family:NK;color:#222;z-index:5">'
              f'<div style="font-family:Jua;font-size:36px;color:#d6281e;margin-bottom:6px">📖 {t["word"]}</div>'
              f'<div style="font-size:31px;line-height:1.4;font-weight:500">{t["desc"]}</div></div>')
    h=h.replace('<body>','<body>'+body,1)
    p=out.replace('.png','.html'); open(p,'w').write(h)
    subprocess.run(['google-chrome','--headless=new','--no-sandbox','--disable-gpu','--hide-scrollbars','--allow-file-access-from-files','--window-size=1080,1350','--virtual-time-budget=2000',f'--screenshot={out}',f'file://{p}'],stderr=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
if __name__=='__main__':
    for d in json.load(open(sys.argv[1])): render(d,os.path.join(sys.argv[2],d['file']))
