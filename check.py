"""경마 말머리 목록이 깃허브 서버에서 읽히는지 확인하는 테스트."""
import html, re, sys, urllib.error, urllib.request

URL = "https://gall.dcinside.com/mgallery/board/lists/?id=pokemontcgpocket&search_head=220"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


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


status, page = fetch()
posts = parse(page)
print("HTTP", status, "| 크기", len(page), "| 글", len(posts))
for p in posts[:5]:
    print(*p, sep=" | ")
if not posts:
    print("--- 응답 앞부분 ---")
    print(page[:800])
    sys.exit(1)
