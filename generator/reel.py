"""뉴뉴가 오늘의 뉴스 5개를 짧게 전하고 "자세한 건 게시물에서"(프로필 게시물 안내)로 끝나는 9:16 세로 영상(릴스용 MP4, 효과음 포함).
스타일 6종: anchor(뉴스 앵커) chat(단톡방) radio(라디오) note(노트 필기) gacha(뉴스 뽑기) board(전광판).

사용법: python3 generator/reel.py <카드폴더> <출력.mp4> [--style auto|anchor|...] [--title "12월 17일 저녁"] [--script reel.json]
- --style auto(기본): 날짜·회차로 6종을 돌려 씀
- 헤드라인(뒤 화면): <카드폴더>/caption.txt 의 "1️⃣ …" 줄들
- 표정: <카드폴더>/cards.json 의 mood (bright → 웃는 얼굴, serious/sad → 담담한 얼굴)
- 뉴뉴 대사(자막): --script JSON {"intro": "...", "lines": ["...", ...], "outro": "..."}. 없으면 헤드라인을 그대로 읽음.
- 소리: 이 스크립트가 직접 합성한 효과음·말소리(삐릭삐릭)·배경 비트(외부 음원 없음)
"""
import argparse, glob, json, math, os, re, subprocess, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 44100
RED, DARK, WHITE, YEL, INK = (214, 30, 40), (14, 20, 36), (255, 255, 255), (255, 212, 59), (34, 34, 34)
JUA = os.path.join(os.path.dirname(__file__), "fonts", "Jua-Regular.ttf")


def font(s):
    return ImageFont.truetype(JUA, s)


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in text.split(" "):
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def nb(text):
    """'11만 7,064명' 같은 숫자는 줄바꿈으로 끊기지 않게 붙여 둠"""
    return re.sub(r"(\d[만억조]) (?=\d)", "\\1\u00a0", text)


def balanced(d, text, f, maxw):
    """한 줄에 안 들어가면 두 줄 길이가 비슷하게 나눔"""
    if d.textlength(text, font=f) <= maxw:
        return [text]
    ws = text.split(" ")
    best = min(range(1, len(ws)), key=lambda k: max(d.textlength(" ".join(ws[:k]), font=f), d.textlength(" ".join(ws[k:]), font=f)))
    two = [" ".join(ws[:best]), " ".join(ws[best:])]
    if max(d.textlength(x, font=f) for x in two) > maxw:  # 두 줄로도 안 되면 세 줄 이상
        return wrap(d, text, f, maxw)
    return two


# ---------------- 뉴뉴 (common.js 의 마스코트를 PIL로 다시 그림) ----------------
def qcurve(x0, y0, cx, cy, x1, y1, n=24):
    return [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1,
             (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1) for t in np.linspace(0, 1, n)]


def mascot(face="happy", mouth="closed", blink=False, size=520):
    S = 4  # 4배로 그린 뒤 줄여서 테두리를 매끄럽게
    im = Image.new("RGBA", (220 * S, 230 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = lambda pts: [(x * S, y * S) for x, y in pts]
    L = lambda pts, w, c=INK: d.line(P(pts), fill=c, width=w * S, joint="curve")
    d.ellipse(P([(22, 33), (198, 217)]), fill=YEL, outline=INK, width=7 * S)
    d.polygon(P([(40, 60), (110, 5), (180, 60)]), fill=WHITE, outline=INK, width=6 * S)
    L([(70, 45), (150, 45)], 5, (153, 153, 153))
    L([(80, 35), (140, 35)], 5, (153, 153, 153))
    if face in ("happy", "curious"):
        for cx in (62, 158):
            d.ellipse(P([(cx - 14, 114), (cx + 14, 130)]), fill=(255, 170, 160))
    if blink:
        L([(68, 98), (92, 98)], 6)
        L([(128, 98), (152, 98)], 6)
    elif face == "happy":
        L(qcurve(66, 98, 80, 82, 94, 98), 6)
        L(qcurve(126, 98, 140, 82, 154, 98), 6)
    else:  # neutral / curious
        for cx in (80, 140):
            d.ellipse(P([(cx - 8, 89), (cx + 8, 105)]), fill=INK)
    if mouth == "open":
        d.ellipse(P([(95, 124), (125, 152)]), fill=INK)
        d.ellipse(P([(101, 138), (119, 150)]), fill=(240, 110, 110))
    elif mouth == "half":
        d.ellipse(P([(97, 130), (123, 146)]), fill=INK)
    elif face == "happy":
        d.polygon(P(qcurve(88, 128, 110, 154, 132, 128)), fill=INK)
    else:
        L([(94, 140), (126, 140)], 7)
    return im.resize((size, round(size * 230 / 220)), Image.LANCZOS)


# ---------------- 소리 ----------------
def tone(freq, dur, amp=0.3, decay=6.0, harm=(1, 0.5, 0.25)):
    t = np.arange(int(dur * SR)) / SR
    return amp * sum(a * np.sin(2 * np.pi * freq * (i + 1) * t) for i, a in enumerate(harm)) * np.exp(-decay * t)


def kick(amp=0.5):
    t = np.arange(int(0.25 * SR)) / SR
    f = 110 * np.exp(-18 * t) + 45
    return amp * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-12 * t)


def blip(freq, amp=0.09):
    t = np.arange(int(0.055 * SR)) / SR
    env = np.minimum(1, t / 0.005) * np.exp(-30 * t)
    sq = np.sign(np.sin(2 * np.pi * freq * t)) * 0.35 + np.sin(2 * np.pi * freq * t)
    return amp * sq * env


def add(buf, s, at):
    i = int(at * SR)
    j = min(len(buf), i + len(s))
    if j > i:
        buf[i:j] += s[: j - i]


# ---------------- 영상 ----------------
def noise(dur, seed=0):
    return np.random.default_rng(seed).standard_normal(int(dur * SR))


def lowpass(x, k):
    c = np.cumsum(np.insert(x, 0, 0))
    y = (c[k:] - c[:-k]) / k
    return np.concatenate([y, np.zeros(k - 1)])


NK = os.path.join(os.path.dirname(__file__), "fonts", "NotoSansKR.ttf")
GAEGU = os.path.join(os.path.dirname(__file__), "fonts", "Gaegu-Bold.ttf")


def nk(s, bold=True):
    f = ImageFont.truetype(NK, s)
    try:
        f.set_variation_by_axes([700 if bold else 500])
    except Exception:
        pass
    return f


def gaegu(s):
    return ImageFont.truetype(GAEGU, s)


OUTRO = "자세한 설명은 프로필(@nyunyu.news)의 카드 게시물에서 확인하세요!"
STYLES = ["anchor", "chat", "radio", "note", "gacha", "board"]
STYLE_KO = dict(anchor="뉴스 앵커", chat="단톡방", radio="라디오", note="노트 필기", gacha="뉴스 뽑기", board="전광판")


class Ctx:
    def __init__(self, folder, title, script, cps):
        cap = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read()
        self.heads = [re.sub(r"^\S*\u20e3\s*", "", l).strip().replace("·", ".") for l in cap.splitlines() if "\u20e3" in l]
        n = self.n = len(self.heads)
        moods = ["bright"] * n
        cj = os.path.join(folder, "cards.json")
        if os.path.exists(cj):
            cs = json.load(open(cj, encoding="utf-8"))
            cs = cs if isinstance(cs, list) else cs.get("cards", [])
            moods = ([c.get("mood", "bright") for c in cs] + moods)[:n]
        sc = json.load(open(script, encoding="utf-8")) if script else {}
        self.title = title or sc.get("title") or "오늘"
        lines = sc.get("lines") or self.heads
        self.cps = cps
        segs = [dict(kind="intro", say=sc.get("intro", f"안녕하세요! {self.title} 뉴스, 뉴뉴가 전해 드려요"), face="happy")]
        for i in range(n):
            segs.append(dict(kind="item", i=i, say=lines[i].replace("·", "."),
                             face="happy" if moods[i] == "bright" else "neutral", mood=moods[i]))
        # 끝 대사는 항상 고정: 릴스에서 게시물로 바로 가는 링크가 없어서 프로필로 안내 (12/17 사용자 요청)
        segs.append(dict(kind="outro", say=OUTRO, face="happy"))
        t0 = 0.0
        for s in segs:
            s["t0"] = t0
            s["type_end"] = len(s["say"]) / cps
            s["dur"] = max(1.8, s["type_end"] + 0.6)
            t0 += s["dur"]
        self.segs, self.total = segs, t0
        self._spr = {}

    def seg(self, t):
        k = max(i for i, s in enumerate(self.segs) if s["t0"] <= t)
        return k, self.segs[k], t - self.segs[k]["t0"]

    def sprite(self, face, mouth, blink, size):
        key = (face, mouth, blink, size)
        if key not in self._spr:
            self._spr[key] = mascot(face, mouth, blink, size)
        return self._spr[key]

    def talk(self, t, s, lt, size):
        talking = lt < s["type_end"]
        mouth = ["closed", "half", "open", "half"][int(lt * 12) % 4] if talking else "closed"
        spr = self.sprite(s["face"], mouth, (t % 2.7) < 0.12, size)
        bob = int(math.sin(t * 9) * 5) if talking else 0
        return spr, bob


def typed_block(dr, s, lt, cps, f, cx, y, maxw, fill, lh, center=True, mid=False):
    """대사를 말하는 속도에 맞춰 한 글자씩 보여 줌. mid=True면 y를 가운데로 보고 위아래 맞춤."""
    sl = balanced(dr, nb(s["say"]), f, maxw)
    if mid:
        y = y - lh * (len(sl) - 1) / 2
    left = int(lt * cps) + 1 if lt < s["type_end"] else 10 ** 6
    for j, l in enumerate(sl):
        full = l.replace("\u00a0", " ")
        x = cx - dr.textlength(full, font=f) / 2 if center else cx
        dr.text((x, y + lh * j), full[:max(0, left)], font=f, fill=fill, anchor="lm")
        left -= len(l) + 1
    return len(sl)


def gradient(c1, c2):
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        v = y / H
        d.line((0, y, W, y), fill=tuple(int(a + (b - a) * v) for a, b in zip(c1, c2)))
    return im


# ======================= 1. 뉴스 앵커 =======================
def style_anchor(c):
    base = gradient((20, 40, 90), (40, 60, 60))
    d = ImageDraw.Draw(base)
    for x in range(0, W, 60):
        for y in range(220, 1200, 60):
            d.ellipse((x + 28, y + 28, x + 32, y + 32), fill=(60, 85, 140))
    d.rectangle((0, 70, W, 180), fill=RED)
    d.rectangle((0, 70, 300, 180), fill=WHITE)
    d.text((150, 125), "뉴뉴 뉴스", font=font(60), fill=RED, anchor="mm")
    d.text((W - 40, 125), c.title, font=font(48), fill=WHITE, anchor="rm")
    desk = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    dd = ImageDraw.Draw(desk)
    dd.rounded_rectangle((70, 0, W - 70, 60), 20, fill=(235, 240, 250))
    dd.polygon([(110, 50), (W - 110, 50), (W - 150, 300), (150, 300)], fill=(30, 45, 90))
    dd.rectangle((150, 120, W - 150, 140), fill=RED)
    dd.text((W // 2, 210), "NYUNYU NEWS", font=font(64), fill=WHITE, anchor="mm")
    DY, MS = 1230, 600
    MW, MH = c.sprite("happy", "closed", False, MS).size
    MX, MY = (W - MW) // 2, DY - int(MH * 0.8)
    SX, SY, SW, SH = 60, 225, W - 120, 470
    screens = []
    for s in c.segs:
        im = Image.new("RGB", (SW, SH), WHITE)
        sd = ImageDraw.Draw(im)
        sd.rectangle((0, 0, SW - 1, SH - 1), outline=INK, width=8)
        if s["kind"] == "item":
            sd.rounded_rectangle((40, 40, 230, 130), 20, fill=RED)
            sd.text((135, 85), f"{s['i'] + 1} / {c.n}", font=font(58), fill=WHITE, anchor="mm")
            hf = font(76)
            ls = balanced(sd, nb(c.heads[s["i"]]), hf, SW - 100)
            y0 = 290 - 48 * (len(ls) - 1)
            for k, l in enumerate(ls):
                sd.text((SW // 2, y0 + 96 * k), l.replace("\u00a0", " "), font=hf, fill=INK, anchor="mm")
        elif s["kind"] == "intro":
            sd.text((SW // 2, 160), "오늘의 뉴스", font=font(110), fill=INK, anchor="mm")
            sd.text((SW // 2, 320), f"{c.n}가지", font=font(150), fill=RED, anchor="mm")
        else:
            sd.rectangle((8, 8, SW - 9, SH - 9), fill=YEL)
            sd.text((SW // 2, 120), "자세한 내용은", font=font(90), fill=INK, anchor="mm")
            sd.text((SW // 2, 245), "프로필 게시물에서!", font=font(92), fill=RED, anchor="mm")
            sd.text((SW // 2, 370), "@nyunyu.news", font=font(64), fill=INK, anchor="mm")
        screens.append(im)
    subf = font(52)

    def frame(t):
        k, s, lt = c.seg(t)
        im = base.copy()
        dr = ImageDraw.Draw(im)
        p = ease(lt / 0.35)
        if k > 0 and lt < 0.35:
            im.paste(screens[k - 1], (SX, SY - int(p * (SH + 60))))
        im.paste(screens[k], (SX, SY + int((1 - p) * (SH + 600))))
        im.paste(base.crop((0, 0, W, 191)), (0, 0))
        if int(t * 2) % 2 == 0:
            dr.ellipse((40, 22, 64, 46), fill=RED)
        dr.text((76, 34), "LIVE", font=font(36), fill=WHITE, anchor="lm")
        dr.rectangle((0, 180, int(W * t / c.total), 190), fill=YEL)
        spr, bob = c.talk(t, s, lt, MS)
        im.paste(spr, (MX, MY + bob), spr)
        im.paste(desk, (0, DY), desk)
        nl = len(balanced(dr, nb(s["say"]), subf, W - 140))
        dr.rounded_rectangle((40, 1500, W - 40, 1540 + 70 * nl), 24, fill=(0, 0, 0))
        typed_block(dr, s, lt, c.cps, subf, W // 2, 1555, W - 140, WHITE, 70)
        return im
    return frame


# ======================= 2. 단톡방 =======================
def style_chat(c):
    BG = (178, 199, 218)
    base = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(base)
    head_h = 230
    f_msg, f_name = nk(44, False), nk(30)
    MAXW = 700
    # 말풍선 이미지 미리 만들기
    bubbles = []
    for s in c.segs:
        tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        if s["kind"] == "item":
            head = f"{s['i'] + 1}. {c.heads[s['i']]}"
            hl = wrap(tmp, head, nk(44), MAXW - 60)
        else:
            hl = []
        bl = wrap(tmp, s["say"], f_msg, MAXW - 60)
        bw = max([tmp.textlength(x, font=nk(44)) for x in hl] + [tmp.textlength(x, font=f_msg) for x in bl]) + 60
        bh = 36 + 62 * (len(hl) + len(bl)) + (14 if hl else 0)
        im = Image.new("RGBA", (int(bw) + 170, bh + 50), (0, 0, 0, 0))
        bd = ImageDraw.Draw(im)
        bd.rounded_rectangle((0, 0, 120, 120), 40, fill=WHITE)
        spr = mascot(s["face"], "closed", False, 100)
        im.paste(spr, (10, 12), spr)
        bd.text((150, 18), "뉴뉴", font=f_name, fill=(60, 60, 70), anchor="lm")
        col = (255, 235, 130) if s["kind"] == "outro" else WHITE
        bd.rounded_rectangle((140, 44, 140 + bw, 44 + bh), 30, fill=col)
        y = 44 + 18 + 31
        for x in hl:
            bd.text((170, y), x, font=nk(44), fill=RED, anchor="lm")
            y += 62
        if hl:
            y += 14
        for x in bl:
            bd.text((170, y), x, font=f_msg, fill=INK, anchor="lm")
            y += 62
        bubbles.append(im)
    TYPE = 0.45
    for s in c.segs:
        s["show"] = s["t0"] + TYPE

    def frame(t):
        k, s, lt = c.seg(t)
        im = base.copy()
        dr = ImageDraw.Draw(im)
        # 아래에서부터 쌓기
        y = 1580
        typing = lt < TYPE
        if typing:
            ty = y - 120
            dr.rounded_rectangle((40, ty, 160, ty + 120), 40, fill=WHITE)
            spr = c.sprite(s["face"], "closed", False, 100)
            im.paste(spr, (50, ty + 12), spr)
            dr.rounded_rectangle((180, ty + 30, 360, ty + 110), 30, fill=WHITE)
            for j in range(3):
                on = int(t * 6) % 3 == j
                dr.ellipse((220 + 50 * j - 11, ty + 59, 220 + 50 * j + 11, ty + 81), fill=(80, 80, 90) if on else (180, 180, 190))
            y = ty - 30
        shown = [j for j in range(len(c.segs)) if c.segs[j]["show"] <= t]
        for j in reversed(shown):
            b = bubbles[j]
            if j == shown[-1]:
                p = ease((t - c.segs[j]["show"]) / 0.25)
                y -= int(b.height * p)
                bb = b if p > 0.99 else b.resize((max(1, int(b.width * (0.85 + 0.15 * p))), max(1, int(b.height * (0.85 + 0.15 * p)))))
                im.paste(bb, (40, y), bb)
            else:
                y -= b.height
                im.paste(b, (40, y), b)
            y -= 30
            if y < head_h - 200:
                break
        # 상단 바
        dr.rectangle((0, 0, W, head_h), fill=(160, 184, 206))
        spr = c.sprite("happy", "closed", False, 110)
        im.paste(spr, (40, 80), spr)
        dr.text((170, 125), "뉴뉴 뉴스방", font=nk(50), fill=INK, anchor="lm")
        dr.text((170, 185), c.title + " 뉴스", font=nk(32, False), fill=(70, 80, 95), anchor="lm")
        return im
    return frame


# ======================= 3. 라디오 =======================
def style_radio(c):
    base = gradient((52, 22, 70), (20, 10, 35))
    d = ImageDraw.Draw(base)
    for i in range(60):  # 방음벽 무늬
        x, y = (i * 173) % W, 200 + (i * 97) % 900
        d.rounded_rectangle((x, y, x + 70, y + 70), 12, fill=(64, 32, 84))
    d.text((W // 2, 130), "뉴뉴 라디오", font=font(70), fill=WHITE, anchor="mm")
    d.text((W // 2, 200), c.title + " 뉴스", font=font(40), fill=(220, 190, 255), anchor="mm")
    MS = 470
    MW, MH = c.sprite("happy", "closed", False, MS).size
    MX, MY = (W - MW) // 2 - 60, 620
    # 헤드폰
    hp = Image.new("RGBA", (MW + 80, MH), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hp)
    hd.arc((20, 40, MW + 60, MH + 60), 200, 340, fill=(40, 40, 50), width=26)
    hd.rounded_rectangle((0, MH // 2 - 30, 70, MH // 2 + 110), 30, fill=(230, 60, 90), outline=INK, width=6)
    hd.rounded_rectangle((MW + 10, MH // 2 - 30, MW + 80, MH // 2 + 110), 30, fill=(230, 60, 90), outline=INK, width=6)
    # 마이크
    mic = Image.new("RGBA", (260, 520), (0, 0, 0, 0))
    md = ImageDraw.Draw(mic)
    md.line((130, 200, 130, 520), fill=(90, 90, 100), width=22)
    md.rounded_rectangle((60, 0, 200, 230), 70, fill=(70, 70, 80), outline=INK, width=6)
    for y in range(30, 210, 26):
        md.line((80, y, 180, y), fill=(120, 120, 130), width=6)
    f_head, subf = font(56), font(48)

    def frame(t):
        k, s, lt = c.seg(t)
        im = base.copy()
        dr = ImageDraw.Draw(im)
        # ON AIR
        glow = 0.6 + 0.4 * (math.sin(t * 6) > 0)
        col = (int(255 * glow), int(40 * glow), int(60 * glow))
        dr.rounded_rectangle((330, 260, 750, 380), 26, outline=col, width=10, fill=(40, 10, 20))
        dr.text((540, 320), "ON AIR", font=font(80), fill=col, anchor="mm")
        spr, bob = c.talk(t, s, lt, MS)
        im.paste(spr, (MX, MY + bob), spr)
        im.paste(hp, (MX - 40, MY + bob - 30), hp)
        im.paste(mic, (MX + MW + 40, MY + 150), mic)
        # 음파
        talking = lt < s["type_end"]
        for j in range(24):
            hgt = 10 + (abs(math.sin(t * 13 + j * 1.7)) * 70 if talking else 4)
            x = 110 + j * 36
            dr.rounded_rectangle((x, 1230 - hgt, x + 20, 1230 + hgt), 8, fill=(255, 200, 90))
        # 사연 카드
        dr.rounded_rectangle((50, 1320, W - 50, 1760), 34, fill=(255, 248, 235))
        if s["kind"] == "item":
            dr.rounded_rectangle((90, 1365, 300, 1430), 20, fill=(150, 60, 200))
            dr.text((195, 1398), f"NEWS {s['i'] + 1}/{c.n}", font=font(40), fill=WHITE, anchor="mm")
            ls = balanced(dr, nb(c.heads[s["i"]]), f_head, W - 220)
            for j, l in enumerate(ls):
                dr.text((W // 2, 1480 + 64 * j), l.replace("\u00a0", " "), font=f_head, fill=INK, anchor="mm")
            top = 1480 + 64 * len(ls) + 10
            typed_block(dr, s, lt, c.cps, font(42), W // 2, top + 25, W - 200, (110, 60, 140), 56)
        else:
            typed_block(dr, s, lt, c.cps, subf, W // 2, 1540, W - 200, INK, 64, mid=True)
        return im
    return frame


# ======================= 4. 노트 필기 =======================
def style_note(c):
    PAPER, LINE, MARG = (255, 252, 238), (190, 215, 240), (240, 150, 150)
    base = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(base)
    for y in range(300, 1900, 80):
        d.line((0, y, W, y), fill=LINE, width=3)
    d.line((120, 0, 120, H), fill=MARG, width=4)
    for y in range(120, 1900, 260):  # 스프링 구멍
        d.ellipse((40, y, 80, y + 40), fill=(225, 220, 205))
    d.text((150, 200), f"{c.title} 뉴스 노트", font=gaegu(84), fill=(40, 60, 140), anchor="lm")
    d.line((150, 250, 820, 250), fill=(240, 200, 80), width=14)
    hf = gaegu(58)
    ROW0, RH = 330, 170
    rows = []
    for i in range(c.n):
        im = Image.new("RGBA", (W - 170, RH), (0, 0, 0, 0))
        rd = ImageDraw.Draw(im)
        ls = balanced(rd, nb(c.heads[i]), hf, W - 330)
        for j, l in enumerate(ls):
            rd.text((110, 52 + 66 * j), l.replace("\u00a0", " "), font=hf, fill=(30, 30, 40), anchor="lm")
        rows.append(im)
    MS = 300
    BX, BY = 360, 1270

    def frame(t):
        k, s, lt = c.seg(t)
        im = base.copy()
        dr = ImageDraw.Draw(im)
        for i in range(c.n):
            si = c.segs[i + 1]
            if t < si["t0"]:
                break
            y = ROW0 + i * RH
            # 번호 동그라미
            dr.ellipse((150, y + 18, 220, y + 88), outline=RED, width=6)
            dr.text((185, y + 53), str(i + 1), font=gaegu(50), fill=RED, anchor="mm")
            p = min(1, (t - si["t0"]) / 0.9)  # 글씨 써지는 중
            wv = int(rows[i].width * p)
            if wv > 0:
                seg_im = rows[i].crop((0, 0, wv, RH))
                im.paste(seg_im, (130, y), seg_im)
            if p >= 1:
                dr.line((W - 120, y + 50, W - 100, y + 75), fill=(40, 160, 80), width=9)
                dr.line((W - 100, y + 75, W - 60, y + 20), fill=(40, 160, 80), width=9)
        # 뉴뉴 + 말풍선
        spr, bob = c.talk(t, s, lt, MS)
        im.paste(spr, (40, BY + 40 + bob), spr)
        dr.line((300, BY + 200 + bob, 360, BY + 120 + bob), fill=(240, 180, 60), width=22)  # 연필
        dr.polygon([(352, BY + 110 + bob), (372, BY + 128 + bob), (378, BY + 98 + bob)], fill=INK)
        dr.rounded_rectangle((BX, BY, W - 40, BY + 260), 40, fill=WHITE, outline=INK, width=5)
        dr.polygon([(BX + 2, BY + 150), (BX - 40, BY + 190), (BX + 2, BY + 200)], fill=WHITE)
        dr.line((BX, BY + 150, BX - 40, BY + 190, BX, BY + 200), fill=INK, width=5)
        typed_block(dr, s, lt, c.cps, gaegu(54), (BX + W - 40) // 2, BY + 130, W - BX - 110, INK, 66, mid=True)
        if s["kind"] == "outro":  # 도장
            p = ease(lt / 0.3)
            st = Image.new("RGBA", (700, 260), (0, 0, 0, 0))
            sd = ImageDraw.Draw(st)
            sd.rounded_rectangle((10, 10, 690, 250), 30, outline=RED, width=14, fill=(255, 255, 255, 230))
            sd.text((350, 95), "자세한 건", font=font(80), fill=RED, anchor="mm")
            sd.text((350, 185), "프로필 게시물에서!", font=font(72), fill=RED, anchor="mm")
            sc = 1.6 - 0.6 * p
            st = st.rotate(-8, expand=True, resample=Image.BICUBIC)
            st = st.resize((int(st.width * sc), int(st.height * sc)))
            im.paste(st, ((W - st.width) // 2, 760 - st.height // 2), st)
        return im
    return frame


# ======================= 5. 뉴스 뽑기 =======================
def style_gacha(c):
    base = gradient((255, 214, 226), (200, 240, 230))
    d = ImageDraw.Draw(base)
    d.text((W // 2, 140), "오늘의 뉴스 뽑기!", font=font(84), fill=(200, 40, 90), anchor="mm")
    d.text((W // 2, 220), c.title, font=font(44), fill=(90, 60, 90), anchor="mm")
    CX, CY, R = 540, 520, 220
    cols = [(255, 99, 132), (255, 205, 86), (75, 192, 192), (153, 102, 255), (54, 162, 235), (255, 159, 64)]
    d.rectangle((CX - 200, CY + 150, CX + 200, CY + 420), fill=(230, 60, 80), outline=INK, width=8)
    d.rounded_rectangle((CX - 70, CY + 330, CX + 70, CY + 410), 20, fill=(60, 30, 40))
    d.ellipse((CX - R, CY - R, CX + R, CY + R), fill=(235, 250, 255), outline=INK, width=8)
    rng = np.random.default_rng(5)
    for j in range(16):
        a, r = rng.random() * 2 * math.pi, rng.random() * (R - 70)
        x, y = CX + r * math.cos(a), CY + 60 + abs(r * math.sin(a)) * 0.6
        d.ellipse((x - 45, y - 45, x + 45, y + 45), fill=cols[j % 6], outline=INK, width=5)
    d.ellipse((CX - R + 40, CY - R + 40, CX - R + 110, CY - R + 90), fill=WHITE)
    hf = font(66)
    MS = 270

    def frame(t):
        k, s, lt = c.seg(t)
        im = base.copy()
        dr = ImageDraw.Draw(im)
        # 손잡이 돌리기
        ang = (lt / 0.4) * math.pi if (s["kind"] == "item" and lt < 0.4) else 0
        hx, hy = CX, CY + 230
        dr.ellipse((hx - 60, hy - 60, hx + 60, hy + 60), fill=(255, 230, 120), outline=INK, width=6)
        dr.line((hx - 50 * math.cos(ang), hy - 50 * math.sin(ang), hx + 50 * math.cos(ang), hy + 50 * math.sin(ang)), fill=INK, width=18)
        if s["kind"] == "item":
            col = cols[s["i"] % 6]
            if lt < 0.85:  # 캡슐이 나와서 떨어짐
                p = ease((lt - 0.35) / 0.4)
                if lt > 0.35:
                    y = CY + 370 + p * 330
                    dr.ellipse((CX - 70, y - 70, CX + 70, y + 70), fill=col, outline=INK, width=6)
                    dr.line((CX - 70, y, CX + 70, y), fill=INK, width=6)
            else:  # 열린 캡슐 + 쪽지
                p = ease((lt - 0.85) / 0.3)
                dr.pieslice((CX - 330 - 70, 1000, CX - 330 + 70, 1140), 180, 360, fill=col, outline=INK, width=6)
                dr.pieslice((CX + 330 - 70, 1000, CX + 330 + 70, 1140), 0, 180, fill=col, outline=INK, width=6)
                pw, ph = int(900 * (0.4 + 0.6 * p)), int(400 * (0.4 + 0.6 * p))
                slip = Image.new("RGBA", (900, 400), (0, 0, 0, 0))
                sd = ImageDraw.Draw(slip)
                sd.rounded_rectangle((0, 0, 899, 399), 30, fill=WHITE, outline=INK, width=6)
                sd.rounded_rectangle((30, 30, 220, 100), 20, fill=col)
                sd.text((125, 65), f"{s['i'] + 1}번 뉴스", font=font(42), fill=WHITE, anchor="mm")
                ls = balanced(sd, nb(c.heads[s["i"]]), hf, 820)
                for j, l in enumerate(ls):
                    sd.text((450, 230 - 40 * (len(ls) - 1) + 82 * j), l.replace("\u00a0", " "), font=hf, fill=INK, anchor="mm")
                slip = slip.resize((pw, ph))
                im.paste(slip, ((W - pw) // 2, 1000 + (400 - ph) // 2), slip)
        else:
            card = Image.new("RGBA", (900, 400), (0, 0, 0, 0))
            sd = ImageDraw.Draw(card)
            sd.rounded_rectangle((0, 0, 899, 399), 30, fill=YEL if s["kind"] == "outro" else WHITE, outline=INK, width=6)
            if s["kind"] == "intro":
                sd.text((450, 130), "오늘의 뉴스", font=font(90), fill=INK, anchor="mm")
                sd.text((450, 270), f"{c.n}개 뽑아 볼게요!", font=font(80), fill=(200, 40, 90), anchor="mm")
            else:
                sd.text((450, 110), "자세한 내용은", font=font(76), fill=INK, anchor="mm")
                sd.text((450, 215), "프로필 게시물에서!", font=font(84), fill=RED, anchor="mm")
                sd.text((450, 320), "@nyunyu.news", font=font(56), fill=INK, anchor="mm")
            im.paste(card, ((W - 900) // 2, 1000), card)
        spr, bob = c.talk(t, s, lt, MS)
        im.paste(spr, (40, 1440 + bob), spr)
        dr.rounded_rectangle((340, 1450, W - 40, 1690), 36, fill=WHITE, outline=INK, width=5)
        typed_block(dr, s, lt, c.cps, font(46), (340 + W - 40) // 2, 1570, W - 440, INK, 62, mid=True)
        return im
    return frame


# ======================= 6. 전광판 =======================
def style_board(c):
    base = gradient((10, 14, 40), (30, 20, 60))
    d = ImageDraw.Draw(base)
    rng = np.random.default_rng(7)
    x = 0
    while x < W:  # 빌딩 실루엣과 창문
        bw, bh = int(rng.integers(120, 220)), int(rng.integers(500, 1100))
        d.rectangle((x, H - bh, x + bw, H), fill=(22, 26, 50))
        for wy in range(H - bh + 30, H, 70):
            for wx in range(x + 20, x + bw - 30, 50):
                if rng.random() < 0.35:
                    d.rectangle((wx, wy, wx + 24, wy + 34), fill=(255, 220, 120))
        x += bw + 10
    for i in range(80):
        sx, sy = int(rng.integers(0, W)), int(rng.integers(0, 700))
        d.ellipse((sx, sy, sx + 4, sy + 4), fill=(200, 200, 255))
    # 전광판 틀
    BX0, BY0, BX1, BY1 = 40, 300, W - 40, 900
    d.rectangle((BX0 - 20, BY0 - 20, BX1 + 20, BY1 + 20), fill=(60, 60, 70))
    d.rectangle((BX0, BY0, BX1, BY1), fill=(8, 8, 8))
    d.rectangle((W // 2 - 20, BY1 + 20, W // 2 + 20, 1150), fill=(60, 60, 70))
    BW, BH = BX1 - BX0, BY1 - BY0
    # LED 점 마스크
    mask = Image.new("L", (BW, BH), 0)
    md = ImageDraw.Draw(mask)
    for yy in range(0, BH, 10):
        for xx in range(0, BW, 10):
            md.ellipse((xx + 1, yy + 1, xx + 8, yy + 8), fill=255)
    dim = Image.new("RGB", (BW, BH), (8, 8, 8))
    dim.paste(Image.new("RGB", (BW, BH), (40, 25, 10)), (0, 0), mask)
    boards = []
    ORG = (255, 150, 30)
    for s in c.segs:
        txt = Image.new("RGB", (BW, BH), (0, 0, 0))
        td = ImageDraw.Draw(txt)
        if s["kind"] == "item":
            td.text((BW // 2, 90), f"NEWS {s['i'] + 1}/{c.n}", font=font(80), fill=(80, 220, 255), anchor="mm")
            ls = balanced(td, nb(c.heads[s["i"]]), font(96), BW - 60)
            for j, l in enumerate(ls):
                td.text((BW // 2, 330 - 55 * (len(ls) - 1) + 115 * j), l.replace("\u00a0", " "), font=font(96), fill=ORG, anchor="mm")
        elif s["kind"] == "intro":
            td.text((BW // 2, 200), "오늘의 뉴스", font=font(140), fill=ORG, anchor="mm")
            td.text((BW // 2, 400), f"{c.n}가지!", font=font(150), fill=(80, 220, 255), anchor="mm")
        else:
            td.text((BW // 2, 160), "자세한 내용은", font=font(110), fill=ORG, anchor="mm")
            td.text((BW // 2, 310), "프로필 게시물에서!", font=font(100), fill=(255, 80, 80), anchor="mm")
            td.text((BW // 2, 460), "@nyunyu.news", font=font(80), fill=(80, 220, 255), anchor="mm")
        lit = dim.copy()
        lit.paste(txt, (0, 0), Image.composite(mask, Image.new("L", (BW, BH), 0), txt.convert("L").point(lambda v: 255 if v > 40 else 0)))
        boards.append(lit)
    MS = 330

    def frame(t):
        k, s, lt = c.seg(t)
        im = base.copy()
        dr = ImageDraw.Draw(im)
        # 위에서 아래로 한 줄씩 켜지는 효과
        p = min(1, lt / 0.4)
        cut = int(BH * p)
        if k > 0 and cut < BH:
            im.paste(boards[k - 1].crop((0, cut, BW, BH)), (BX0, BY0 + cut))
        if cut > 0:
            im.paste(boards[k].crop((0, 0, BW, cut)), (BX0, BY0))
        spr, bob = c.talk(t, s, lt, MS)
        im.paste(spr, (60, 1260 + bob), spr)
        dr.rounded_rectangle((400, 1240, W - 40, 1520), 36, fill=WHITE)
        dr.polygon([(402, 1380), (350, 1420), (402, 1430)], fill=WHITE)
        typed_block(dr, s, lt, c.cps, font(48), (400 + W - 40) // 2, 1380, W - 500, INK, 64, mid=True)
        dr.text((W // 2, 200), f"뉴뉴 뉴스  {c.title}", font=font(56), fill=WHITE, anchor="mm")
        return im
    return frame


# ======================= 소리 =======================
SOUND = dict(
    anchor=dict(jingle=[(587.3, 0), (587.3, .15), (880, .3)], bass=[110, 110, 87.3, 98], bpm=120, blip=1),
    chat=dict(jingle=[(784, 0), (1046.5, .12)], bass=[130.8, 110, 98, 110], bpm=100, blip=0),
    radio=dict(jingle=[(523.3, 0), (659.3, .12), (784, .24), (1046.5, .36)], bass=[87.3, 98, 110, 98], bpm=90, blip=1),
    note=dict(jingle=[(659.3, 0), (784, .15), (880, .3)], bass=[130.8, 146.8, 164.8, 146.8], bpm=96, blip=1),
    gacha=dict(jingle=[(880, 0), (1174.7, .1), (1318.5, .2), (1760, .3)], bass=[146.8, 164.8, 196, 164.8], bpm=128, blip=1),
    board=dict(jingle=[(440, 0), (660, .1), (880, .2)], bass=[73.4, 73.4, 82.4, 98], bpm=110, blip=1),
)


def soundtrack(c, style, path):
    cfg = SOUND[style]
    total = c.total
    buf = np.zeros(int((total + 1) * SR))
    for f, at in cfg["jingle"]:
        add(buf, tone(f, 0.4, 0.18, 8), at)
    rng = np.random.default_rng(3)
    for s in c.segs:
        if style == "chat":  # 카톡 알림 느낌 '띠링'
            at = s["t0"] + 0.45
            add(buf, tone(1318.5, 0.25, 0.14, 14, (1, 0.2)), at)
            add(buf, tone(1760, 0.4, 0.12, 10, (1, 0.2)), at + 0.09)
            continue
        if s["kind"] == "item":
            if style == "gacha":
                for j in range(4):
                    add(buf, tone(2200, 0.03, 0.12, 80, (1,)), s["t0"] + j * 0.1)
                add(buf, tone(600, 0.15, 0.2, 20) * np.linspace(1, 0, int(0.15 * SR)), s["t0"] + 0.85)
                add(buf, tone(1568, 0.5, 0.12, 8), s["t0"] + 0.9)
            elif style == "note":
                sc = lowpass(noise(0.9, s["i"]), 6) * 0.07 * (0.6 + 0.4 * np.sign(np.sin(np.linspace(0, 40, int(0.9 * SR)))))
                add(buf, sc, s["t0"])
            elif style == "board":
                for j in range(5):
                    add(buf, tone(880 + 220 * j, 0.06, 0.08, 40, (1, 0.5)), s["t0"] + j * 0.07)
            else:
                add(buf, tone(1760.0, 0.6, 0.12, 8, (1, 0.3, 0.1)), s["t0"])
        if cfg["blip"]:
            bf = 560 if s["face"] == "happy" else 470
            for i, ch in enumerate(s["say"]):
                if ch != " " and i % 2 == 0:
                    add(buf, blip(bf * (1 + 0.25 * rng.random())), s["t0"] + i / c.cps)
    beat = 60 / cfg["bpm"]
    t, b = 0.5, 0
    while t < total - 0.5:
        add(buf, kick(0.2), t)
        add(buf, tone(cfg["bass"][(b // 2) % 4], beat * 0.9, 0.07, 4, (1, 0.3)), t)
        if style in ("radio", "note") and b % 2 == 1:
            add(buf, tone(cfg["bass"][(b // 2) % 4] * 4, 0.3, 0.03, 6), t)
        t += beat
        b += 1
    oa = c.segs[-1]["t0"] + c.segs[-1]["type_end"]
    for f in (523.3, 659.3, 784.0, 1046.5):
        add(buf, tone(f, 1.8, 0.09, 2.0), oa)
    end = int(total * SR)
    fade = int(0.5 * SR)
    buf[end - fade:end] *= np.linspace(1, 0, fade)
    buf = buf[:end]
    buf = buf / (np.abs(buf).max() + 1e-9) * 0.89
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32767).astype(np.int16).tobytes())


def auto_style(folder):
    """폴더 이름(YYYY-MM-DD-morning|evening)으로 회차마다 스타일을 돌려 씀"""
    import datetime
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})-(morning|evening)", os.path.abspath(folder))
    if not m:
        return STYLES[0]
    day = datetime.date(int(m[1]), int(m[2]), int(m[3])).toordinal()
    return STYLES[(day * 2 + (m[4] == "evening")) % len(STYLES)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("out")
    ap.add_argument("--style", default="auto", choices=["auto"] + STYLES)
    ap.add_argument("--title", default="")
    ap.add_argument("--script", default="", help="기본값: <카드폴더>/reel.json (있으면)")
    ap.add_argument("--cps", type=float, default=16.0, help="자막 글자/초")
    a = ap.parse_args()
    script = a.script or (os.path.join(a.folder, "reel.json") if os.path.exists(os.path.join(a.folder, "reel.json")) else "")
    style = auto_style(a.folder) if a.style == "auto" else a.style
    c = Ctx(a.folder, a.title, script, a.cps)
    frame = globals()["style_" + style](c)
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    soundtrack(c, style, wav)
    pr = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-shortest", "-movflags", "+faststart", a.out],
        stdin=subprocess.PIPE)
    for f in range(int(round(c.total * FPS))):
        pr.stdin.write(frame(f / FPS).tobytes())
    pr.stdin.close()
    pr.wait()
    print(a.out, f"스타일 {style}({STYLE_KO[style]}), {c.n}개, {c.total:.1f}초")


if __name__ == "__main__":
    main()
