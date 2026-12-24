"""경마 말머리 새 글을 찾고, 올라온 시각과 발견한 시각의 차이를 delay.csv에 남긴다."""
import csv, html, json, os, re, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://gall.dcinside.com/mgallery/board/lists/?id=pokemontcgpocket&search_head=220"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

KST = timezone(timedelta(hours=9))
END = datetime(2026, 12, 25, 20, 40, tzinfo=KST)  # 하루 측정이 끝나는 시각
STATE, LOG = "state.json", "delay.csv"

BUSY_URL = "https://gall.dcinside.com/board/lists/?id=comic_new6"  # 글이 많은 갤러리로 지연 측정
BUSY_STATE, BUSY_LOG = "state_comic.json", "delay_comic.csv"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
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


def record_busy(posts, now):
    """글이 많은 갤러리는 확인 한 번을 한 줄로 요약해 적는다."""
    posts = [p for p in posts if "공지" not in p[1]]  # 위에 고정된 공지는 뺀다
    newest = max(p[0] for p in posts)
    if os.path.exists(BUSY_STATE):
        last = json.load(open(BUSY_STATE))["last"]
        new = [p for p in posts if p[0] > last and p[3]]
        if new:
            late = [(now - datetime.strptime(p[3], "%Y-%m-%d %H:%M:%S").replace(tzinfo=KST)).total_seconds() / 60 for p in new]
            first = not os.path.exists(BUSY_LOG)
            with open(BUSY_LOG, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if first:
                    w.writerow(["확인 시각", "새 글 수", "평균 늦은 분", "최대 늦은 분", "첫 페이지 넘침"])
                w.writerow([now.strftime("%Y-%m-%d %H:%M:%S"), len(new), round(sum(late) / len(late), 1),
                            round(max(late), 1), "예" if min(p[0] for p in posts) > last + 1 else "아니오"])
    json.dump({"last": newest}, open(BUSY_STATE, "w"))


def run(name, url, save):
    now = datetime.now(KST)
    status, page = fetch(url)
    posts = parse(page)
    print(name, "| HTTP", status, "| 글", len(posts), "| 확인", now.strftime("%H:%M:%S"))
    for p in posts[:3]:
        print("  ", *p, sep=" | ")
    if not posts:
        print(page[:800])
        return False
    save(posts, now)
    return True


if __name__ == "__main__":
    if datetime.now(KST) > END:
        print("측정이 끝났습니다.")
        sys.exit(0)
    ok = [run("경마", URL, record), run("만화갤", BUSY_URL, record_busy)]
    sys.exit(0 if all(ok) else 1)
