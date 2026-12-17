#!/usr/bin/env python3
"""네이버 뉴스 '많이 본 뉴스'·'댓글 많은 뉴스' 순위를 모아 반응이 컸던 이슈를 뽑는다.

사용법:
  python3 generator/hot_news.py --slot morning   # 아침 회차: 어제 18:00 이후
  python3 generator/hot_news.py --slot evening   # 저녁 회차: 오늘 07:30 이후
  python3 generator/hot_news.py --since "2026-12-17 07:30" [--top 25] [--json out.json]

동작:
  - news.naver.com 순위 페이지(언론사 80여 곳 x 각 5위)를 읽는다.
    popularDay = 조회수 기준, popularMemo = 댓글 수 기준. 둘 다 네이버가 집계한 순위다.
  - 직전 회차 게시 시각(--since) 이후에 나온 기사만 남긴다 (게시 전까지 쌓인 반응을 본다).
  - 제목이 비슷한 기사를 한 이슈로 묶고, 이슈마다 점수를 매긴다.
      점수 = 조회 순위 점수 합 + 댓글 순위 점수 합 x 1.2  (1위 5점 … 5위 1점)
    여러 언론사의 순위에 동시에 오른 이슈일수록 점수가 높다.
  - 좋아요 수, 정확한 조회수·댓글 수는 네이버가 공개 페이지에 주지 않아 쓰지 않는다.
"""
import argparse
import datetime as dt
import json
import re
import sys
import urllib.request

KST = dt.timezone(dt.timedelta(hours=9))
BASE = "https://news.naver.com/main/ranking/{kind}.naver?date={date}"
KINDS = {"popularDay": "view", "popularMemo": "comment"}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

BOX_RE = re.compile(r'<div class="rankingnews_box">(.*?)</ul>', re.S)
NAME_RE = re.compile(r'<strong class="rankingnews_name">([^<]*)</strong>')
ITEM_RE = re.compile(
    r'list_ranking_num">(\d+).*?<a href="(https://n\.news\.naver\.com/article/\d+/\d+)[^"]*"[^>]*class="list_title[^"]*"[^>]*>(.*?)</a>'
    r'\s*<span class="list_time[^"]*">([^<]*)</span>', re.S)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read()
    for enc in ("utf-8", "euc-kr", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("cp949", "replace")


def unescape(s):
    import html
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def parse_time(label, page_date, now):
    """'3시간전', '15분전', '2일전', '2026.12.16.' 같은 표시를 KST 시각으로 바꾼다."""
    label = label.strip()
    m = re.match(r"(\d+)\s*(분|시간|일)\s*전", label)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        delta = {"분": dt.timedelta(minutes=n), "시간": dt.timedelta(hours=n), "일": dt.timedelta(days=n)}[unit]
        return now - delta
    m = re.match(r"(\d{4})\.(\d{1,2})\.(\d{1,2})\.?\s*(\d{1,2})?:?(\d{2})?", label)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        h = int(m.group(4) or 12)
        mi = int(m.group(5) or 0)
        return dt.datetime(y, mo, d, h, mi, tzinfo=KST)
    # 알 수 없으면 해당 순위 날짜 정오로 둔다
    return dt.datetime.combine(page_date, dt.time(12, 0), tzinfo=KST)


def collect(dates, now):
    arts = {}
    for date in dates:
        for kind, tag in KINDS.items():
            url = BASE.format(kind=kind, date=date.strftime("%Y%m%d"))
            try:
                html = fetch(url)
            except Exception as e:  # noqa: BLE001
                print(f"[경고] {url} 읽기 실패: {e}", file=sys.stderr)
                continue
            for box in BOX_RE.findall(html):
                nm = NAME_RE.search(box)
                press = unescape(nm.group(1)) if nm else "?"
                for rank, link, title, tlabel in ITEM_RE.findall(box):
                    rank = int(rank)
                    a = arts.setdefault(link, {
                        "title": unescape(title), "link": link, "press": press,
                        "time": parse_time(tlabel, date, now), "view": 0, "comment": 0,
                        "view_ranks": [], "comment_ranks": [],
                    })
                    a[tag] = max(a[tag], 6 - rank)
                    a[f"{tag}_ranks"].append(rank)
    return list(arts.values())


STOP = set("단독 속보 종합 영상 포토 사진 오늘 이번 결국 무슨 일 이유 지금 공식 발표 현장 논란 했다 한다 하는 있다 없다 위해 대한 관련".split())


def keys(title):
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", title)
    toks = re.findall(r"[가-힣A-Za-z0-9]{2,}", t)
    out = set()
    for tok in toks:
        if tok in STOP:
            continue
        # 조사를 대충 떼기 위해 한글 단어는 앞 2~3글자로 줄인 것도 키로 쓴다
        out.add(tok)
        if re.match(r"[가-힣]", tok) and len(tok) >= 3:
            out.add(tok[:3])
            out.add(tok[:2])
    return out


def cluster(arts):
    groups = []
    for a in sorted(arts, key=lambda x: -(x["view"] + x["comment"])):
        k = keys(a["title"])
        best, best_s = None, 0
        for g in groups:
            inter = len(k & g["keys"])
            s = inter / max(1, min(len(k), len(g["keys"])))
            if inter >= 3 and s > best_s:
                best, best_s = g, s
        if best and best_s >= 0.3:
            best["items"].append(a)
            best["keys"] |= k
        else:
            groups.append({"keys": set(k), "items": [a]})
    for g in groups:
        g["view_score"] = sum(i["view"] for i in g["items"])
        g["comment_score"] = sum(i["comment"] for i in g["items"])
        g["score"] = round(g["view_score"] + 1.2 * g["comment_score"], 1)
        g["presses"] = sorted({i["press"] for i in g["items"]})
    return sorted(groups, key=lambda g: -g["score"])


def slot_since(slot, now):
    today = now.date()
    if slot == "morning":  # 직전 회차 = 어제 18:00
        return dt.datetime.combine(today - dt.timedelta(days=1), dt.time(18, 0), tzinfo=KST)
    return dt.datetime.combine(today, dt.time(7, 30), tzinfo=KST)  # 저녁: 오늘 07:30


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot", choices=["morning", "evening"])
    ap.add_argument("--since", help='KST 시각 "YYYY-MM-DD HH:MM" (직전 게시 시각)')
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--json", help="결과를 JSON으로도 저장")
    args = ap.parse_args()

    now = dt.datetime.now(KST)
    if args.since:
        since = dt.datetime.strptime(args.since, "%Y-%m-%d %H:%M").replace(tzinfo=KST)
    else:
        since = slot_since(args.slot or ("morning" if now.hour < 12 else "evening"), now)
    # 직전 게시보다 조금 앞서 나온 기사도 그 뒤에 반응이 쌓였을 수 있어 1시간 여유를 둔다
    cutoff = since - dt.timedelta(hours=1)
    dates = sorted({since.date(), now.date()})

    arts = collect(dates, now)
    if not arts:
        print("순위 데이터를 하나도 못 읽었습니다 (news.naver.com 접속 확인).", file=sys.stderr)
        sys.exit(2)
    arts = [a for a in arts if a["time"] >= cutoff]
    groups = cluster(arts)[: args.top]

    print(f"# 네이버 많이 본·댓글 많은 뉴스 집계 ({since:%m/%d %H:%M} 이후 기사, {now:%m/%d %H:%M} KST 기준)")
    print("# 점수 = 조회순위점수 + 1.2 x 댓글순위점수 (언론사별 1위 5점 ~ 5위 1점, 기사 합산)\n")
    out = []
    for n, g in enumerate(groups, 1):
        rep = max(g["items"], key=lambda i: i["view"] + i["comment"])
        print(f"{n:2d}. [{g['score']:>5}] 조회 {g['view_score']} / 댓글 {g['comment_score']} · 기사 {len(g['items'])}건 · {', '.join(g['presses'][:6])}")
        for i in sorted(g["items"], key=lambda i: -(i["view"] + i["comment"]))[:3]:
            print(f"      - {i['title']} ({i['press']}, {i['time']:%m/%d %H시}) {i['link']}")
        out.append({
            "rank": n, "score": g["score"], "view_score": g["view_score"], "comment_score": g["comment_score"],
            "presses": g["presses"], "headline": rep["title"],
            "articles": [{**i, "time": i["time"].isoformat()} for i in g["items"]],
        })
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"since": since.isoformat(), "generated": now.isoformat(), "issues": out}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
