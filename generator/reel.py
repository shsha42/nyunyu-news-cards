"""카드 5장을 '뉴스 속보' 형식의 9:16 세로 영상(릴스용 MP4, 효과음 포함)으로 만든다.

사용법: python3 generator/reel.py <카드폴더> <출력.mp4> [--title "12월 17일 저녁"] [--per 2.6]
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


def soundtrack(total, intro, per, n, path):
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
    ap.add_argument("--per", type=float, default=2.6, help="카드 한 장 시간(초)")
    ap.add_argument("--intro", type=float, default=1.4)
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(a.folder, "[1-9]-*.jpg")))
    cap = open(os.path.join(a.folder, "caption.txt"), encoding="utf-8").read()
    heads = [re.sub(r"^\S*\u20e3\s*", "", l).strip() for l in cap.splitlines() if "\u20e3" in l]
    heads = [h.replace("·", ".") for h in heads]  # Jua 폰트에 가운뎃점이 없음
    n = len(files)
    assert len(heads) >= n, f"caption.txt 헤드라인 {len(heads)}개 < 카드 {n}장"

    CW = 960
    cards = [Image.open(f).convert("RGB") for f in files]
    cards = [c.resize((CW, round(c.height * CW / c.width)), Image.LANCZOS) for c in cards]
    CH = cards[0].height
    CX, CY = (W - CW) // 2, 215

    # 공통 배경 + 상단 속보 바
    base = Image.new("RGB", (W, H), DARK)
    d = ImageDraw.Draw(base)
    for y in range(H):  # 은은한 세로 그라데이션
        v = int(14 + 18 * y / H)
        d.line((0, y, W, y), fill=(v, v + 6, v + 24))
    d.rectangle((0, 70, W, 180), fill=RED)
    d.rectangle((0, 70, 260, 180), fill=WHITE)
    d.text((130, 125), "속보", font=font(72), fill=RED, anchor="mm")
    d.text((290, 125), "뉴뉴 뉴스", font=font(56), fill=WHITE, anchor="lm")
    if a.title:
        d.text((W - 40, 125), a.title, font=font(40), fill=WHITE, anchor="rm")

    hf = font(54)
    head_imgs = []
    for i in range(n):
        im = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
        dd = ImageDraw.Draw(im)
        lines = wrap(dd, heads[i], hf, W - 220)[:2]
        h = 40 + 66 * len(lines)
        dd.rectangle((0, 0, W, h), fill=WHITE + (255,))
        dd.rectangle((0, 0, 130, h), fill=RED + (255,))
        dd.text((65, h // 2), f"{i + 1}", font=font(76), fill=WHITE, anchor="mm")
        for k, l in enumerate(lines):
            dd.text((160, 20 + 66 * k + 33), l, font=hf, fill=DARK, anchor="lm")
        head_imgs.append(im.crop((0, 0, W, h)))

    tf = font(40)
    ticker_text = "   |   ".join(heads[:n]) + "   |   "
    tw = int(ImageDraw.Draw(base).textlength(ticker_text, font=tf))
    ticker = Image.new("RGB", (tw * 2, 80), YEL)
    td = ImageDraw.Draw(ticker)
    td.text((0, 40), ticker_text, font=tf, fill=DARK, anchor="lm")
    td.text((tw, 40), ticker_text, font=tf, fill=DARK, anchor="lm")
    HY = CY + CH + 25          # 헤드라인 바 위치
    TY = 1660                  # 하단 자막(티커)

    total = a.intro + n * a.per

    def frame(t):
        im = base.copy()
        dr = ImageDraw.Draw(im)
        # LIVE 깜빡이
        if int(t * 2) % 2 == 0:
            dr.ellipse((40, 22, 64, 46), fill=RED)
        dr.text((76, 34), "LIVE", font=font(36), fill=WHITE, anchor="lm")
        # 티커
        off = int(t * 160) % tw
        im.paste(ticker.crop((off, 0, off + W, 80)), (0, TY))
        dr.rectangle((0, TY, 150, TY + 80), fill=RED)
        dr.text((75, TY + 40), "NEWS", font=font(40), fill=WHITE, anchor="mm")

        if t < a.intro:  # 인트로: 큰 '속보' 타이틀
            p = ease(t / 0.35)
            s = 0.6 + 0.4 * p
            box = Image.new("RGB", (900, 420), RED)
            bd = ImageDraw.Draw(box)
            bd.text((450, 150), "속보", font=font(190), fill=WHITE, anchor="mm")
            bd.text((450, 330), f"오늘의 뉴스 {n}가지", font=font(70), fill=YEL, anchor="mm")
            box = box.resize((int(900 * s), int(420 * s)))
            im.paste(box, ((W - box.width) // 2, 760 - box.height // 2))
            return im

        tt = t - a.intro
        i = min(int(tt / a.per), n - 1)
        lt = tt - i * a.per
        # 카드: 오른쪽에서 밀려 들어오고, 천천히 살짝 확대
        z = 1.0 + 0.03 * (lt / a.per)
        c = cards[i].resize((int(CW * z), int(CH * z))) if z > 1.001 else cards[i]
        x = CX - (c.width - CW) // 2 + int((1 - ease(lt / 0.3)) * W)
        y = CY - (c.height - CH) // 2
        if i > 0 and lt < 0.3:  # 이전 카드는 왼쪽으로 나감
            im.paste(cards[i - 1], (CX - int(ease(lt / 0.3) * W), CY))
        im.paste(c, (x, y))
        # 헤드라인 바: 살짝 늦게 왼쪽에서 들어옴
        hp = ease((lt - 0.2) / 0.3)
        if hp > 0:
            hi = head_imgs[i]
            im.paste(hi, (int((hp - 1) * W), HY), hi)
        # 진행 막대
        dr.rectangle((0, 180, int(W * (tt / (n * a.per))), 190), fill=YEL)
        return im

    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    soundtrack(total, a.intro, a.per, n, wav)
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
    print(a.out, f"{n}장, {total:.1f}초")


if __name__ == "__main__":
    main()
