"""카드 폴더(cards/<날짜-슬롯>)의 JPEG를 인스타그램 캐러셀로 게시.
토큰은 환경의 Network secret(graph.facebook.com, Authorization 헤더)이 자동으로 붙인다.
사용: python3 publish.py <카드폴더> [--dry-run] [--no-story] [--story-only]
- 캐러셀은 1-xxx.jpg … 5-xxx.jpg(숫자로 시작하는 JPEG)만 올린다.
- 폴더에 story.jpg(generator/story.py로 만듦)가 있으면 피드 게시 직후 스토리도 올린다.
  스토리가 실패해도 피드 게시는 그대로 두고, "스토리 실패"를 출력한 뒤 종료 코드 2로 끝난다.
  스토리만 다시 올리려면 --story-only.
"""
import json, sys, time, glob, os, urllib.request, urllib.parse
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

def post_story(url):
    cid = call(f"{IG_ID}/media", {"image_url": url, "media_type": "STORIES"}, "POST")["id"]
    wait_ready(cid)
    sid = call(f"{IG_ID}/media_publish", {"creation_id": cid}, "POST")["id"]
    print("스토리 게시 완료:", sid)

def main(folder, dry, story=True, story_only=False):
    rel = os.path.relpath(os.path.abspath(folder), os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    imgs = sorted(glob.glob(os.path.join(folder, "[0-9]-*.jpg")))
    caption = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read().strip()
    urls = [REPO_RAW + rel + "/" + os.path.basename(p) for p in imgs]
    for u in urls:  # 공개 주소에서 열리는지 먼저 확인
        urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=30)
    sp = os.path.join(folder, "story.jpg")
    surl = REPO_RAW + rel + "/story.jpg" if story and os.path.exists(sp) else None
    if surl: urllib.request.urlopen(urllib.request.Request(surl, method="HEAD"), timeout=30)
    elif story: print("※ story.jpg가 없어 스토리는 건너뜀 (python3 generator/story.py 로 만들 수 있음)")
    if story_only and not surl: raise SystemExit("--story-only인데 story.jpg가 없어요")
    print("이미지:", *urls, sep="\n  "); print("스토리:", surl); print("캡션:\n" + caption)
    if dry: return
    if not story_only: post_feed(urls, caption)
    if surl:
        try: post_story(surl)
        except SystemExit as e:
            print("스토리 실패:", e); sys.exit(2)

def post_feed(urls, caption):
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
    a = sys.argv
    main(a[1], "--dry-run" in a, "--no-story" not in a, "--story-only" in a)
