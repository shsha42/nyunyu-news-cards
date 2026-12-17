"""회차 폴더의 caption.txt(1️⃣~5️⃣ 줄)로 인스타 스토리용 세로 이미지(1080x1920) story.jpg를 만든다.
사용: python3 generator/story.py cards/<폴더>
- 뉴스 제목 5줄은 caption.txt의 1️⃣~5️⃣ 줄을 그대로 쓴다(캡션과 스토리 내용이 항상 같게).
- 카드 중 하나라도 mood가 sad면 마스코트는 담담한 표정(neutral), serious가 있으면 궁금한 표정(curious), 모두 bright면 웃는 표정(happy).
- 인스타 스토리 화면 위·아래 약 250px는 프로필·답장창에 가려지므로 중요한 글자는 그 안쪽에 둔다.
"""
import json, os, re, sys, subprocess, html
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
NUMS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]

def main(folder):
    folder = folder.rstrip("/")
    name = os.path.basename(folder)
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})-(morning|evening)$", name)
    if not m: sys.exit(f"폴더 이름이 YYYY-MM-DD-morning|evening 형식이 아니에요: {name}")
    _, mo, dd, slot = m.groups()
    morning = slot == "morning"
    label = f"{'☀️' if morning else '🌙'} {int(mo)}월 {int(dd)}일 {'아침' if morning else '저녁'} 뉴스"
    cap = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read()
    heads = []
    for n in NUMS:
        line = next((l for l in cap.splitlines() if l.strip().startswith(n)), None)
        if not line: sys.exit(f"caption.txt에 {n} 줄이 없어요")
        heads.append(line.strip()[len(n):].strip())
    src = next((l.strip() for l in cap.splitlines() if l.strip().startswith("출처:")), "")
    moods = {c.get("mood") for c in json.load(open(os.path.join(folder, "cards.json"), encoding="utf-8"))}
    face = "neutral" if "sad" in moods else "curious" if "serious" in moods else "happy"
    bg = "#fff6d9" if morning else "#e7ecff"
    dot = "#f3d98b" if morning else "#c7d2fe"
    badge = "#ff5a5f" if morning else "#4f46e5"
    rows = "".join(f'<div class="r"><span class="n">{i+1}</span><span class="t">{html.escape(h)}</span></div>' for i, h in enumerate(heads))
    page = f"""<html><head><meta charset="utf-8"><style>
@font-face{{font-family:'NK';src:url('file://{HERE}/fonts/NotoSansKR.ttf')}}
@font-face{{font-family:'Jua';src:url('file://{HERE}/fonts/Jua-Regular.ttf')}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1080px;height:1920px;overflow:hidden;position:relative;font-family:'Jua';word-break:keep-all;color:#222;
background:{bg};background-image:radial-gradient({dot} 2px,transparent 2px);background-size:22px 22px}}
.badge{{position:absolute;top:230px;left:70px;background:{badge};color:#fff;font-size:44px;padding:12px 30px;border:5px solid #222;border-radius:20px;transform:rotate(-3deg);box-shadow:6px 6px 0 #222}}
.h{{position:absolute;top:340px;left:70px;right:70px;font-size:84px;line-height:1.12}}
.list{{position:absolute;top:560px;left:60px;right:60px;display:flex;flex-direction:column;gap:22px}}
.r{{background:#fff;border:5px solid #222;border-radius:26px;box-shadow:6px 6px 0 #222;padding:18px 28px;display:flex;gap:24px;align-items:center;min-height:128px}}
.n{{flex:none;width:76px;height:76px;border-radius:50%;background:{badge};color:#fff;font-size:46px;display:flex;align-items:center;justify-content:center;border:4px solid #222}}
.t{{font-size:48px;line-height:1.25}}
.mm{{position:absolute;left:40px;bottom:215px}}
.bub{{position:absolute;left:310px;right:60px;bottom:320px;background:#fff;border:5px solid #222;border-radius:36px;padding:24px 30px;font-size:50px;line-height:1.3}}
.src{{position:absolute;top:1320px;left:70px;right:70px;font-family:'NK';font-size:28px;line-height:1.4;color:#555}}
.handle{{position:absolute;right:70px;bottom:245px;font-size:38px;color:#555}}
</style></head><body>
<div class="badge">{label}</div>
<div class="h">오늘 세상에<br>무슨 일이 있었을까?</div>
<div class="list">{rows}</div>
<div class="src">{html.escape(src)}</div>
<div class="mm"><span data-m="#ffd43b,{face},250"></span></div>
<div class="bub">자세한 건 새 게시물에서<br>쉽게 볼 수 있어요 👀</div>
<div class="handle">@nyunyu.news</div>
<script src="file://{HERE}/common.js"></script></body></html>"""
    tmp = f"/tmp/story-{name}"
    os.makedirs(tmp, exist_ok=True)
    hp, pp = os.path.join(tmp, "story.html"), os.path.join(tmp, "story.png")
    open(hp, "w", encoding="utf-8").write(page)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--allow-file-access-from-files", "--window-size=1080,1920", "--virtual-time-budget=2000",
                    f"--screenshot={pp}", f"file://{hp}"], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    out = os.path.join(folder, "story.jpg")
    Image.open(pp).convert("RGB").save(out, quality=92)
    print("스토리 이미지:", out, "(PNG 확인용:", pp + ")")

if __name__ == "__main__":
    main(sys.argv[1])
