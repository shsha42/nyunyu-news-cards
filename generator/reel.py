"""뉴뉴가 뉴스 앵커처럼 오늘의 뉴스 5개를 짧게 전하는 9:16 세로 영상(릴스용 MP4, 효과음 포함).

사용법: python3 generator/reel.py <카드폴더> <출력.mp4> [--title "12월 17일 저녁"] [--script reel.json]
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
    return [" ".join(ws[:best]), " ".join(ws[best:])]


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
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("out")
    ap.add_argument("--title", default="")
    ap.add_argument("--script", default="")
    ap.add_argument("--cps", type=float, default=16.0, help="자막 글자/초")
    a = ap.parse_args()

    cap = open(os.path.join(a.folder, "caption.txt"), encoding="utf-8").read()
    heads = [re.sub(r"^\S*\u20e3\s*", "", l).strip().replace("·", ".") for l in cap.splitlines() if "\u20e3" in l]
    n = len(heads)
    moods = ["bright"] * n
    cj = os.path.join(a.folder, "cards.json")
    if os.path.exists(cj):
        cs = json.load(open(cj, encoding="utf-8"))
        cs = cs if isinstance(cs, list) else cs.get("cards", [])
        moods = [c.get("mood", "bright") for c in cs][:n] + moods[len(cs):]
    sc = json.load(open(a.script, encoding="utf-8")) if a.script else {}
    title = a.title or "오늘"
    lines = sc.get("lines") or heads
    segs = [dict(kind="intro", say=sc.get("intro", f"안녕하세요! {title} 뉴스, 뉴뉴가 전해 드려요"), face="happy")]
    for i in range(n):
        segs.append(dict(kind="item", i=i, say=lines[i].replace("·", "."), face="happy" if moods[i] == "bright" else "neutral"))
    segs.append(dict(kind="outro", say=sc.get("outro", "자세한 내용은 게시물에서 확인하세요!"), face="happy"))
    t0 = 0.0
    for s in segs:
        s["t0"] = t0
        s["type_end"] = len(s["say"]) / a.cps
        s["dur"] = max(1.8, s["type_end"] + 0.6)
        t0 += s["dur"]
    total = t0

    sprites = {}
    for f in ("happy", "neutral"):
        for m in ("closed", "half", "open"):
            for b in (False, True):
                sprites[f, m, b] = mascot(f, m, b, 600)
    MW, MH = sprites["happy", "closed", False].size

    # 배경: 스튜디오
    base = Image.new("RGB", (W, H), DARK)
    d = ImageDraw.Draw(base)
    for y in range(H):
        v = y / H
        d.line((0, y, W, y), fill=(int(20 + 20 * v), int(40 + 20 * v), int(90 - 30 * v)))
    for x in range(0, W, 60):
        for y in range(220, 1200, 60):
            d.ellipse((x + 28, y + 28, x + 32, y + 32), fill=(60, 85, 140))
    d.rectangle((0, 70, W, 180), fill=RED)
    d.rectangle((0, 70, 300, 180), fill=WHITE)
    d.text((150, 125), "뉴뉴 뉴스", font=font(60), fill=RED, anchor="mm")
    d.text((W - 40, 125), title, font=font(48), fill=WHITE, anchor="rm")
    # 책상
    desk = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    dd = ImageDraw.Draw(desk)
    dd.rounded_rectangle((70, 0, W - 70, 60), 20, fill=(235, 240, 250))
    dd.polygon([(110, 50), (W - 110, 50), (W - 150, 300), (150, 300)], fill=(30, 45, 90))
    dd.rectangle((150, 120, W - 150, 140), fill=RED)
    dd.text((W // 2, 210), "NYUNYU NEWS", font=font(64), fill=WHITE, anchor="mm")
    DY = 1230
    MX, MY = (W - MW) // 2, DY - int(MH * 0.8)

    # 뒤 화면 (세그먼트별)
    SX, SY, SW, SH = 60, 225, W - 120, 470
    screens = []
    for s in segs:
        im = Image.new("RGB", (SW, SH), WHITE)
        sd = ImageDraw.Draw(im)
        sd.rectangle((0, 0, SW - 1, SH - 1), outline=INK, width=8)
        if s["kind"] == "item":
            sd.rounded_rectangle((40, 40, 230, 130), 20, fill=RED)
            sd.text((135, 85), f"{s['i'] + 1} / {n}", font=font(58), fill=WHITE, anchor="mm")
            hf = font(76)
            ls = balanced(sd, nb(heads[s["i"]]), hf, SW - 100)
            y0 = 290 - 48 * (len(ls) - 1)
            for k, l in enumerate(ls):
                sd.text((SW // 2, y0 + 96 * k), l.replace("\u00a0", " "), font=hf, fill=INK, anchor="mm")
        elif s["kind"] == "intro":
            sd.text((SW // 2, 160), "오늘의 뉴스", font=font(110), fill=INK, anchor="mm")
            sd.text((SW // 2, 320), f"{n}가지", font=font(150), fill=RED, anchor="mm")
        else:
            sd.rectangle((8, 8, SW - 9, SH - 9), fill=YEL)
            sd.text((SW // 2, 120), "자세한 내용은", font=font(90), fill=INK, anchor="mm")
            sd.text((SW // 2, 245), "게시물에서 확인!", font=font(100), fill=RED, anchor="mm")
            sd.text((SW // 2, 370), "@nyunyu.news", font=font(64), fill=INK, anchor="mm")
        screens.append(im)

    subf = font(52)
    SUBY = 1500

    def frame(t):
        k = max(i for i, s in enumerate(segs) if s["t0"] <= t)
        s = segs[k]
        lt = t - s["t0"]
        im = base.copy()
        dr = ImageDraw.Draw(im)
        if int(t * 2) % 2 == 0:
            dr.ellipse((40, 22, 64, 46), fill=RED)
        dr.text((76, 34), "LIVE", font=font(36), fill=WHITE, anchor="lm")
        dr.rectangle((0, 180, int(W * t / total), 190), fill=YEL)
        # 화면 전환: 아래에서 위로 넘김
        p = ease(lt / 0.35) if k > 0 else ease(lt / 0.3)
        if k > 0 and lt < 0.35:
            im.paste(screens[k - 1], (SX, SY - int(p * (SH + 60))))
            dr.rectangle((0, 0, W, 190), fill=None)
        im.paste(screens[k], (SX, SY + int((1 - p) * (SH + 600))))
        # 헤더가 화면 위로 덮이게 다시 그림
        im.paste(base.crop((0, 0, W, 191)), (0, 0))
        if int(t * 2) % 2 == 0:
            dr.ellipse((40, 22, 64, 46), fill=RED)
        dr.text((76, 34), "LIVE", font=font(36), fill=WHITE, anchor="lm")
        dr.rectangle((0, 180, int(W * t / total), 190), fill=YEL)
        # 뉴뉴
        talking = lt < s["type_end"]
        mouth = ["closed", "half", "open", "half"][int(lt * 12) % 4] if talking else "closed"
        blink = (t % 2.7) < 0.12
        bob = int(math.sin(t * 9) * 5) if talking else 0
        spr = sprites[s["face"], mouth, blink]
        im.paste(spr, (MX, MY + bob), spr)
        im.paste(desk, (0, DY), desk)
        # 자막 (타자 치듯)
        shown = s["say"][: int(lt * a.cps) + 1] if talking else s["say"]
        sl = balanced(dr, nb(s["say"]), subf, W - 140)
        dr.rounded_rectangle((40, SUBY, W - 40, SUBY + 40 + 70 * len(sl)), 24, fill=(0, 0, 0))
        left = len(shown)
        for j, l in enumerate(sl):
            part = l[:max(0, left)].replace("\u00a0", " ")
            left -= len(l) + 1
            dr.text((W // 2 - dr.textlength(l.replace("\u00a0", " "), font=subf) / 2, SUBY + 55 + 70 * j), part, font=subf, fill=WHITE, anchor="lm")
        return im

    # 소리
    buf = np.zeros(int((total + 0.5) * SR))
    for f, at in ((587.3, 0.0), (587.3, 0.15), (880.0, 0.30)):
        add(buf, tone(f, 0.4, 0.18, 8), at)
    rng = np.random.default_rng(3)
    for s in segs:
        if s["kind"] != "intro":
            add(buf, tone(1760.0, 0.6, 0.12, 8, (1, 0.3, 0.1)), s["t0"])
        base_f = 560 if s["face"] == "happy" else 470
        for c in range(len(s["say"])):
            if s["say"][c] != " " and c % 2 == 0:
                add(buf, blip(base_f * (1 + 0.25 * rng.random())), s["t0"] + c / a.cps)
    t = 0.5
    bass = [110.0, 110.0, 87.3, 98.0]
    b = 0
    while t < total - 0.5:
        add(buf, kick(0.22), t)
        add(buf, tone(bass[(b // 2) % 4], 0.45, 0.07, 4, (1, 0.3)), t)
        t += 0.5
        b += 1
    oa = segs[-1]["t0"]
    for f in (523.3, 659.3, 784.0, 1046.5):
        add(buf, tone(f, 1.8, 0.09, 2.0), oa + s["type_end"])
    end = int(total * SR)
    fade = int(0.5 * SR)
    buf[end - fade:end] *= np.linspace(1, 0, fade)
    buf = buf[:end]
    buf = buf / (np.abs(buf).max() + 1e-9) * 0.89
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32767).astype(np.int16).tobytes())

    pr = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", a.out],
        stdin=subprocess.PIPE)
    for f in range(int(round(total * FPS))):
        pr.stdin.write(frame(f / FPS).tobytes())
    pr.stdin.close()
    pr.wait()
    print(a.out, f"{n}개, {total:.1f}초")


if __name__ == "__main__":
    main()
