"""카드 5장을 옆으로 넘어가는 9:16 세로 영상(릴스용 MP4)으로 만든다.

사용법: python3 generator/reel.py <카드폴더> <출력.mp4> [--title "12월 17일 아침 뉴스"] [--hold 5]
카드(1080x1350, 4:5)를 1080x1920 프레임 가운데에 두고, 위에는 제목, 아래에는 페이지 점을 그린다.
무음 영상이다(음악 없음).
"""
import argparse, glob, os, subprocess
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FPS = 30
BG = (255, 246, 224)
INK = (40, 30, 20)
ACCENT = (230, 120, 40)
FONT = os.path.join(os.path.dirname(__file__), "fonts", "Jua-Regular.ttf")


def ease(t):  # ease-in-out cubic
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("out")
    ap.add_argument("--title", default="")
    ap.add_argument("--hold", type=float, default=5.0, help="카드 한 장 멈춰 있는 시간(초)")
    ap.add_argument("--slide", type=float, default=0.45, help="넘어가는 시간(초)")
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(a.folder, "[1-9]-*.jpg")))
    cards = [Image.open(f).convert("RGB") for f in files]
    n = len(cards)
    cw, ch = cards[0].size
    if cw != W:
        cards = [c.resize((W, round(c.height * W / c.width)), Image.LANCZOS) for c in cards]
        cw, ch = cards[0].size
    top = (H - ch) // 2

    big = ImageFont.truetype(FONT, 64)
    mid = ImageFont.truetype(FONT, 40)
    base = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(base)
    d.text((W // 2, top // 2 - 40), "뉴뉴의 세상 탐험", font=big, fill=INK, anchor="mm")
    if a.title:
        d.text((W // 2, top // 2 + 40), a.title, font=mid, fill=ACCENT, anchor="mm")
    d.text((W // 2, top + ch + 150), "@nyunyu.news", font=mid, fill=INK, anchor="mm")
    dots_y = top + ch + 70

    def frame(pos):  # pos: 0..n-1 실수, 현재 보이는 카드 위치
        im = base.copy()
        for i, c in enumerate(cards):
            x = round((i - pos) * W)
            if -W < x < W:
                im.paste(c, (x, top))
        dd = ImageDraw.Draw(im)
        cur = round(pos)
        gap = 44
        x0 = W // 2 - gap * (n - 1) // 2
        for i in range(n):
            r = 13 if i == cur else 9
            col = ACCENT if i == cur else (200, 190, 170)
            dd.ellipse((x0 + i * gap - r, dots_y - r, x0 + i * gap + r, dots_y + r), fill=col)
        return im

    p = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    hold_n, slide_n = round(a.hold * FPS), round(a.slide * FPS)
    for i in range(n):
        still = frame(i).tobytes()
        for _ in range(hold_n):
            p.stdin.write(still)
        if i < n - 1:
            for k in range(1, slide_n + 1):
                p.stdin.write(frame(i + ease(k / slide_n)).tobytes())
    p.stdin.close()
    p.wait()
    print(a.out, f"{n}장, {(n * hold_n + (n - 1) * slide_n) / FPS:.1f}초")


if __name__ == "__main__":
    main()
