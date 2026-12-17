"""오늘의 뉴스 5개를 '뉴스 속보' 형식으로 짧게 예고하는 9:16 세로 영상(릴스용 MP4, 효과음 포함).
헤드라인 5개를 하나씩 발표하고, 마지막에 "자세한 건 게시물에서" 안내로 끝난다.

사용법: python3 generator/reel.py <카드폴더> <출력.mp4> [--title "12월 17일 저녁"] [--per 1.6]
- 카드 이미지: <카드폴더>/1-*.jpg … 5-*.jpg
- 헤드라인: <카드폴더>/caption.txt 의 "1️⃣ …" 줄들
- 소리: 이 스크립트가 직접 합성한 효과음·배경 비트(외부 음원 없음, 저작권 문제 없음)
"""
import argparse, glob, os, re, subprocess, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
RED, DARK, WHITE, YEL = (214, 30, 40), (14, 20, 36), (255, 255, 255), (255, 210, 40)
FDIR = os.path.join(os.path.dirname(__file__), "fonts")
JUA = os.path.join(FDIR, "Jua-Regular.ttf")
SR = 44100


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


# ---------------- 소리 합성 ----------------
def tone(freq, dur, amp=0.3, decay=6.0, harm=(1, 0.5, 0.25)):
    t = np.arange(int(dur * SR)) / SR
    s = sum(a * np.sin(2 * np.pi * freq * (i + 1) * t) for i, a in enumerate(harm))
    return amp * s * np.exp(-decay * t)


def whoosh(dur=0.35, amp=0.25):
    n = int(dur * SR)
    noise = np.random.default_rng(1).standard_normal(n)
    # 간단한 저역통과(이동평균) 폭을 줄여 가며 '쉭' 소리
    out = np.zeros(n)
    k = np.linspace(40, 3, n).astype(int)
    cs = np.cumsum(np.insert(noise, 0, 0))
    for i in range(n):
        a = max(0, i - k[i])
        out[i] = (cs[i + 1] - cs[a]) / (i + 1 - a)
    env = np.sin(np.pi * np.linspace(0, 1, n)) ** 2
    return amp * out / (np.abs(out).max() + 1e-9) * env


def kick(amp=0.5):
    t = np.arange(int(0.25 * SR)) / SR
    f = 110 * np.exp(-18 * t) + 45
    return amp * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-12 * t)


def hat(amp=0.06):
    n = int(0.05 * SR)
    x = np.random.default_rng(2).standard_normal(n)
    x = np.diff(np.insert(x, 0, 0))
    return amp * x * np.exp(-60 * np.arange(n) / SR)


def add(buf, s, at):
    i = int(at * SR)
    j = min(len(buf), i + len(s))
    buf[i:j] += s[: j - i]


def soundtrack(total, intro, per, n, path, outro_at=None):
    buf = np.zeros(int((total + 0.5) * SR))
    # 인트로 징글: 속보 느낌 3음 + 마지막 화음
    for k, (f, at) in enumerate([(587.3, 0.0), (587.3, 0.18), (880.0, 0.36)]):
        add(buf, tone(f, 0.5, 0.22, 7), at)
    for f in (440.0, 554.4, 659.3, 880.0):
        add(buf, tone(f, 1.2, 0.12, 2.5), 0.6)
    add(buf, kick(0.6), 0.6)
    # 배경 비트 (120bpm, 인트로 뒤부터)
    beat = 0.5
    t = intro
    bass = [110.0, 110.0, 87.3, 98.0]
    b = 0
    while t < total - 0.3:
        add(buf, kick(0.35), t)
        add(buf, hat(), t + beat / 2)
        add(buf, tone(bass[(b // 2) % 4], 0.45, 0.10, 4, (1, 0.3)), t)
        # 긴장감 있는 '띠-띠' 펄스 (뉴스 배경음 느낌)
        add(buf, tone(1318.5, 0.08, 0.035, 30, (1,)), t + beat * 0.75)
        t += beat
        b += 1
    # 카드 넘어갈 때: 쉭 + 띵
    for i in range(n):
        at = intro + i * per
        add(buf, whoosh(), max(0, at - 0.25))
        add(buf, tone(1760.0, 0.6, 0.12, 8, (1, 0.3, 0.1)), at + 0.05)
    if outro_at is not None:  # 마무리 화음
        for f in (523.3, 659.3, 784.0, 1046.5):
            add(buf, tone(f, 1.8, 0.10, 2.0), outro_at)
        add(buf, kick(0.5), outro_at)
    # 끝 페이드
    fade = int(0.6 * SR)
    end = int(total * SR)
    buf[end - fade:end] *= np.linspace(1, 0, fade)
    buf[end:] = 0
    buf = buf[: end]
    buf = buf / (np.abs(buf).max() + 1e-9) * 0.89
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32767).astype(np.int16).tobytes())


# ---------------- 화면 ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("out")
    ap.add_argument("--title", default="")
    ap.add_argument("--per", type=float, default=1.6, help="헤드라인 하나 시간(초)")
    ap.add_argument("--intro", type=float, default=1.2)
    ap.add_argument("--outro", type=float, default=2.8)
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(a.folder, "[1-9]-*.jpg")))
    cap = open(os.path.join(a.folder, "caption.txt"), encoding="utf-8").read()
    heads = [re.sub(r"^\S*\u20e3\s*", "", l).strip() for l in cap.splitlines() if "\u20e3" in l]
    heads = [h.replace("·", ".") for h in heads]  # Jua 폰트에 가운뎃점이 없음
    n = len(files)
    assert len(heads) >= n, f"caption.txt 헤드라인 {len(heads)}개 < 카드 {n}장"

    TW, TH = 520, 650  # 현재 뉴스 카드 미리보기
    thumbs = []
    for f in files:
        c = Image.open(f).convert("RGB")
        c = c.resize((TW, round(c.height * TW / c.width)), Image.LANCZOS).crop((0, 0, TW, TH))
        fr = Image.new("RGB", (TW + 16, TH + 16), WHITE)
        fr.paste(c, (8, 8))
        thumbs.append(fr)
    TX, TY0 = (W - TW - 16) // 2, 230

    base = Image.new("RGB", (W, H), DARK)
    d = ImageDraw.Draw(base)
    for y in range(H):
        v = int(14 + 18 * y / H)
        d.line((0, y, W, y), fill=(v, v + 6, v + 24))
    d.rectangle((0, 70, W, 180), fill=RED)
    d.rectangle((0, 70, 260, 180), fill=WHITE)
    d.text((130, 125), "속보", font=font(72), fill=RED, anchor="mm")
    d.text((290, 125), "뉴뉴 뉴스", font=font(56), fill=WHITE, anchor="lm")
    if a.title:
        d.text((W - 40, 125), a.title, font=font(40), fill=WHITE, anchor="rm")

    # 헤드라인 줄 (켜진 것 / 지나간 것)
    hf = font(44)
    RH, RY0, GAP = 120, 920, 14
    rows_on, rows_off = [], []
    for i in range(n):
        for on in (True, False):
            im = Image.new("RGB", (W - 60, RH), WHITE if on else (60, 68, 90))
            dd = ImageDraw.Draw(im)
            dd.rectangle((0, 0, 100, RH), fill=RED if on else (110, 40, 50))
            dd.text((50, RH // 2), str(i + 1), font=font(66), fill=WHITE, anchor="mm")
            lines = wrap(dd, heads[i], hf, W - 60 - 150)[:2]
            y0 = RH // 2 - 26 * (len(lines) - 1)
            for k, l in enumerate(lines):
                dd.text((125, y0 + 52 * k), l, font=hf, fill=DARK if on else (215, 220, 230), anchor="lm")
            (rows_on if on else rows_off).append(im)

    # 마무리 안내 박스
    cta = Image.new("RGB", (TW + 16, TH + 16), YEL)
    cd = ImageDraw.Draw(cta)
    cd.text((cta.width // 2, 190), "자세한 내용은", font=font(66), fill=DARK, anchor="mm")
    cd.text((cta.width // 2, 290), "게시물에서", font=font(84), fill=RED, anchor="mm")
    cd.text((cta.width // 2, 390), "확인하세요!", font=font(66), fill=DARK, anchor="mm")
    cd.text((cta.width // 2, 540), "@nyunyu.news", font=font(46), fill=DARK, anchor="mm")

    total = a.intro + n * a.per + a.outro
    outro_at = a.intro + n * a.per

    def frame(t):
        im = base.copy()
        dr = ImageDraw.Draw(im)
        if int(t * 2) % 2 == 0:
            dr.ellipse((40, 22, 64, 46), fill=RED)
        dr.text((76, 34), "LIVE", font=font(36), fill=WHITE, anchor="lm")

        if t < a.intro:  # 인트로
            p = ease(t / 0.3)
            s = 0.6 + 0.4 * p
            box = Image.new("RGB", (900, 420), RED)
            bd = ImageDraw.Draw(box)
            bd.text((450, 150), "속보", font=font(190), fill=WHITE, anchor="mm")
            bd.text((450, 330), f"오늘의 뉴스 {n}가지", font=font(70), fill=YEL, anchor="mm")
            box = box.resize((int(900 * s), int(420 * s)))
            im.paste(box, ((W - box.width) // 2, 820 - box.height // 2))
            return im

        tt = t - a.intro
        cur = min(int(tt / a.per), n - 1)
        lt = tt - cur * a.per
        dr.rectangle((0, 180, int(W * min(1, tt / (total - a.intro))), 190), fill=YEL)

        # 위: 현재 뉴스 카드 미리보기 / 마무리 안내
        if t < outro_at:
            p = ease(lt / 0.3)
            x = TX + int((1 - p) * W)
            if cur > 0 and lt < 0.3:
                im.paste(thumbs[cur - 1], (TX - int(p * W), TY0))
            im.paste(thumbs[cur], (x, TY0))
        else:
            ot = t - outro_at
            p = ease(ot / 0.3)
            if ot < 0.3:
                im.paste(thumbs[n - 1], (TX - int(p * W), TY0))
            im.paste(cta, (TX + int((1 - p) * W), TY0))

        # 아래: 헤드라인 목록이 하나씩 쌓임
        for i in range(n):
            y = RY0 + i * (RH + GAP)
            if t >= outro_at:
                im.paste(rows_on[i], (30, y))
            elif i < cur:
                im.paste(rows_off[i], (30, y))
            elif i == cur:
                p = ease((lt - 0.05) / 0.3)
                if p > 0:
                    im.paste(rows_on[i], (30 + int((1 - p) * W), y))
        return im

    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    soundtrack(total, a.intro, a.per, n, wav, outro_at)
    p = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", a.out],
        stdin=subprocess.PIPE)
    for k in range(int(round(total * FPS))):
        p.stdin.write(frame(k / FPS).tobytes())
    p.stdin.close()
    p.wait()
    print(a.out, f"{n}개, {total:.1f}초")


if __name__ == "__main__":
    main()
