"""경마 말머리 새 글을 찾고, 올라온 시각과 발견한 시각의 차이를 delay.csv에 남긴다."""
import csv, html, json, os, re, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://gall.dcinside.com/mgallery/board/lists/?id=pokemontcgpocket&search_head=220"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

KST = timezone(timedelta(hours=9))
END = datetime(2026, 12, 25, 20, 40, tzinfo=KST)  # 하루 측정이 끝나는 시각
STATE, LOG = "state.json", "delay.csv"


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def parse(page):
    posts = []
    for row in re.findall(r"<tr[^>]*ub-content.*?</tr>", page, re.S):
        num = re.search(r'gall_num[^>]*>\s*(\d+)', row)
        head = re.search(r'gall_subject[^>]*>(.*?)</td>', row, re.S)
        title = re.search(r'gall_tit.*?<a[^>]*>(.*?)</a>', row, re.S)
        date = re.search(r'gall_date[^>]*title="([^"]+)"', row)
        if num and title:
            clean = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
            posts.append((int(num[1]), clean(head[1]) if head else "", clean(title[1]), date[1] if date else ""))
    return posts


def record(posts, now):
    """새 글을 delay.csv에 적고 새 글 목록을 돌려준다. 첫 실행은 기준 번호만 저장한다."""
    newest = max(p[0] for p in posts)
    if not os.path.exists(STATE):
        json.dump({"last": newest}, open(STATE, "w"))
        return []
    last = json.load(open(STATE))["last"]
    new = sorted(p for p in posts if p[0] > last)
    if new:
        first = not os.path.exists(LOG)
        with open(LOG, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if first:
                w.writerow(["글번호", "올라온 시각", "발견한 시각", "늦은 분"])
            for num, _, _, posted in new:
                t = datetime.strptime(posted, "%Y-%m-%d %H:%M:%S").replace(tzinfo=KST)
                w.writerow([num, posted, now.strftime("%Y-%m-%d %H:%M:%S"), round((now - t).total_seconds() / 60, 1)])
        json.dump({"last": newest}, open(STATE, "w"))
    return new


if __name__ == "__main__":
    now = datetime.now(KST)
    if now > END:
        print("측정이 끝났습니다.")
        sys.exit(0)
    status, page = fetch()
    posts = parse(page)
    print("HTTP", status, "| 글", len(posts), "| 확인", now.strftime("%H:%M:%S"))
    if not posts:
        print(page[:800])
        sys.exit(1)
    for p in record(posts, now):
        print("새 글:", *p, sep=" | ")
