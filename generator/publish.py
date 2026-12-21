"""카드 폴더(cards/<날짜-슬롯>)의 JPEG를 인스타그램 캐러셀로 게시.
토큰은 환경의 Network secret(graph.facebook.com, Authorization 헤더)이 자동으로 붙인다.
사용: python3 publish.py <카드폴더> [--dry-run] [--reel-only] [--no-reel]
카드 폴더에 reel.mp4가 있으면 캐러셀 게시 뒤 릴스도 올린다(share_to_feed=false: 릴스 탭에만 보이고 프로필 그리드엔 안 뜸. 캡션: reel_caption.txt, 없으면 caption.txt 헤드라인으로 자동 작성).
--reel-only: 캐러셀은 건너뛰고 릴스만 (릴스만 실패했을 때 다시 올리기용)
--reel-check: 릴스 컨테이너만 만들어 인스타가 영상을 받아들이는지 확인 (게시는 안 함)
"""
import re, json, sys, time, glob, os, urllib.request, urllib.parse
IG_ID = "17841459955798719"
import subprocess
SHA = subprocess.run(["git","rev-parse","HEAD"],capture_output=True,text=True,cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
# 커밋 SHA 주소를 써서 캐시된 옛 이미지가 올라가는 걸 막는다 (먼저 push 해야 함)
REPO_RAW = f"https://raw.githubusercontent.com/shsha42/nyunyu-news-cards/{SHA}/"
API = "https://graph.facebook.com/"

def call(path, params=None, method="GET"):
    data = urllib.parse.urlencode(params or {}).encode()
    url = API + path + ("" if method == "POST" else "?" + data.decode())
    req = urllib.request.Request(url, data=data if method == "POST" else None, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"API 오류 {e.code}: {e.read().decode()[:500]}")

def wait_ready(cid):
    for _ in range(30):
        s = call(cid, {"fields": "status_code"}).get("status_code")
        if s == "FINISHED": return
        if s == "ERROR": raise SystemExit(f"컨테이너 {cid} 처리 실패")
        time.sleep(3)
    raise SystemExit(f"컨테이너 {cid} 시간 초과")

def reel_caption(folder):
    p = os.path.join(folder, "reel_caption.txt")
    if os.path.exists(p):
        return open(p, encoding="utf-8").read().strip()
    cap = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read()
    heads = [l for l in cap.splitlines() if "\u20e3" in l]
    first = cap.strip().splitlines()[0]
    return "\n".join([first, ""] + heads + ["", "📌 자세한 설명은 프로필(@nyunyu.news) 게시물에서 같은 회차 카드를 확인하세요!", "※ 기사 내용을 바탕으로 뉴뉴가 쉽게 다시 정리했어요.", "", "#뉴스 #오늘의뉴스 #뉴스요약 #릴스 #뉴뉴"])

def publish_reel(folder, dry, check_only=False):
    rel = os.path.relpath(os.path.abspath(folder), os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    mp4 = os.path.join(folder, "reel.mp4")
    if not os.path.exists(mp4):
        print("reel.mp4 없음 → 릴스 건너뜀"); return None
    url = REPO_RAW + rel + "/reel.mp4"
    urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30)
    cap = reel_caption(folder)
    print("릴스 영상:", url); print("릴스 캡션:\n" + cap)
    if dry: return None
    # share_to_feed=false: 릴스 탭에만 올리고 프로필 그리드엔 안 보이게 (12/19 사용자 요청)
    cid = call(f"{IG_ID}/media", {"media_type": "REELS", "video_url": url, "caption": cap, "share_to_feed": "false"}, "POST")["id"]
    for _ in range(60):  # 영상 처리는 몇 분 걸릴 수 있음
        st = call(cid, {"fields": "status_code,status"})
        if st.get("status_code") == "FINISHED": break
        if st.get("status_code") == "ERROR": raise SystemExit(f"릴스 처리 실패: {st}")
        time.sleep(5)
    else:
        raise SystemExit("릴스 처리 시간 초과")
    if check_only:
        print("릴스 컨테이너 확인 OK(게시 안 함):", cid); return None
    mid = call(f"{IG_ID}/media_publish", {"creation_id": cid}, "POST")["id"]
    link = call(mid, {"fields": "permalink"}).get("permalink")
    print("릴스 게시 완료:", mid, link)
    return link

def main(folder, dry):
    rel = os.path.relpath(os.path.abspath(folder), os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    imgs = sorted(glob.glob(os.path.join(folder, "*.jpg")))
    caption = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read().strip()
    # 12/21 사용자 요청: "👉 나한테는:" 줄은 게시물에 넣지 않는다(caption.txt에 남아 있어도 뺀다).
    caption = "\n".join(l for l in caption.split("\n") if not re.match(r"\s*👉\s*나한테는", l))
    urls = [REPO_RAW + rel + "/" + os.path.basename(p) for p in imgs]
    for u in urls:  # 공개 주소에서 열리는지 먼저 확인
        urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=30)
    print("이미지:", *urls, sep="\n  "); print("캡션:\n" + caption)
    if dry: return
    kids = []
    for u in urls:
        cid = call(f"{IG_ID}/media", {"image_url": u, "is_carousel_item": "true"}, "POST")["id"]
        wait_ready(cid); kids.append(cid)
    car = call(f"{IG_ID}/media", {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption}, "POST")["id"]
    wait_ready(car)
    mid = call(f"{IG_ID}/media_publish", {"creation_id": car}, "POST")["id"]
    link = call(mid, {"fields": "permalink"}).get("permalink")
    print("게시 완료:", mid, link)

if __name__ == "__main__":
    f, dry = sys.argv[1], "--dry-run" in sys.argv
    if "--reel-check" in sys.argv:
        publish_reel(f, False, check_only=True)
    else:
        if "--reel-only" not in sys.argv:
            main(f, dry)
        if "--no-reel" not in sys.argv:
            publish_reel(f, dry)
