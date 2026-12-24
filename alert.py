"""data/settings.json에 적힌 주소에서 새 글을 찾아 ntfy로 아이폰 알림을 보낸다."""
import html, json, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from check import fetch, parse

KST = timezone(timedelta(hours=9))
DATA = os.environ.get("DATA_DIR", "data")
TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
MAX_EACH = 5  # 한 번에 이보다 많으면 하나로 묶어 보낸다


def load(name, default):
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(name, value):
    with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=1)


def send(title, message, link):
    body = json.dumps({"topic": TOPIC, "title": title, "message": message, "click": link}).encode()
    req = urllib.request.Request("https://ntfy.sh", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20):
        pass


def pc_url(url):
    """디시 모바일 주소를 넣어도 PC 주소로 바꿔 읽는다."""
    u, q = urlsplit(url), parse_qs(urlsplit(url).query)
    m = re.match(r"/(board|mini)/(\w+)/?$", u.path)
    if u.netloc != "m.dcinside.com" or not m:
        return url
    kind = "mini" if m[1] == "mini" else "mgallery"
    args = {"id": m[2], **({"search_head": q["headid"][0]} if q.get("headid") else {})}
    return f"https://gall.dcinside.com/{kind}/board/lists/?" + urlencode(args)


def phone_url(url, no=""):
    """디시 PC 주소는 아이폰에서 열면 말머리가 빠지므로 모바일 주소로 바꾼다."""
    u, q = urlsplit(url), parse_qs(urlsplit(url).query)
    if u.netloc != "gall.dcinside.com" or not q.get("id"):
        return url
    kind = "mini" if u.path.startswith("/mini/") else "board"
    head = q.get("search_head", [""])[0]
    return f"https://m.dcinside.com/{kind}/{q['id'][0]}" + (f"/{no}" if no else "") + (f"?headid={head}" if head else "")


def dc_posts(url, page):
    """디시 PC 주소: 글 번호와 시각을 정확히 읽는다."""
    return [{"key": n, "title": t, "posted": d, "link": phone_url(url, n)}
            for n, head, t, d in parse(page) if "공지" not in head]


def link_posts(url, page):
    """그 밖의 사이트: 전에 없던 글 링크를 새 글로 본다."""
    host, out = urlsplit(url).netloc, {}
    for href, text in re.findall(r'<a\b[^>]*?href=["\']([^"\'#]+)[^>]*>(.*?)</a>', page, re.S | re.I):
        title = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())
        u = urlsplit(urljoin(url, html.unescape(href)))
        if len(title) < 4 or u.scheme not in ("http", "https") or u.netloc != host:
            continue
        if not re.search(r"\d", u.path + u.query):
            continue
        q = [(k, v) for k, v in parse_qsl(u.query) if k not in ("page", "p", "sort")]
        link = urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), ""))
        out.setdefault(link, {"key": link, "title": title[:120], "posted": "", "link": link})
    return list(out.values())


def find_new(cfg, state, page):
    """(새 글 목록, 다음 상태). 읽은 글이 없으면 ValueError."""
    same = state.get("url") == cfg["url"] and state.get("since") == cfg["since"]
    base = {"url": cfg["url"], "since": cfg["since"]}
    u = urlsplit(cfg["url"])
    if u.netloc == "gall.dcinside.com" and "/lists" in u.path:
        posts = dc_posts(cfg["url"], page)
        if not posts:
            raise ValueError("글 목록을 읽지 못했습니다")
        last = state.get("last", 0) if same else 0
        new = [p for p in posts if p["key"] > last and p["posted"] >= cfg["since"]]
        return sorted(new, key=lambda p: p["key"]), {**base, "last": max(last, *(p["key"] for p in posts), 0)}
    posts = link_posts(cfg["url"], page)
    if not posts:
        raise ValueError("글 목록을 읽지 못했습니다")
    seen = state.get("seen", []) if same else None
    new = [] if seen is None else [p for p in posts if p["key"] not in set(seen)]
    keys = [p["key"] for p in posts]
    return new[::-1], {**base, "seen": (keys + [k for k in seen or [] if k not in set(keys)])[:1000]}


def main():
    status = {"topic": bool(TOPIC), "error": ""}
    cfg = load("settings.json", {})
    if cfg.get("url"):
        cfg["url"] = pc_url(cfg["url"])
    if os.environ.get("TEST") == "true":
        if TOPIC:
            send("테스트 알림", "알림이 잘 연결됐습니다.", phone_url(cfg.get("url", "https://ntfy.sh")))
        print("테스트 알림:", "보냄" if TOPIC else "NTFY_TOPIC 없음")
    if not cfg.get("on"):
        print("알림 꺼짐")
        save("status.json", status)
        return
    try:
        code, page = fetch(cfg["url"])
        if code != 200:
            raise ValueError(f"사이트 응답 {code}")
        new, state = find_new(cfg, load("alert_state.json", {}), page)
        if TOPIC and len(new) > MAX_EACH:
            send(f"{cfg['name']} 새 글 {len(new)}개", "\n".join(p["title"] for p in new[-MAX_EACH:]), phone_url(cfg["url"]))
        elif TOPIC:
            for p in new:
                send(cfg["name"], p["title"], p["link"])
        found = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
        if new:
            rows = [{"title": p["title"], "link": p["link"], "posted": p["posted"], "found": found} for p in new[::-1]]
            save("recent.json", (rows + load("recent.json", []))[:30])
        save("alert_state.json", state)
        print("새 글", len(new))
    except Exception as e:  # 한 번 실패해도 다음 확인에서 다시 시도한다
        status["error"] = str(e)[:200].replace(TOPIC, "***") if TOPIC else str(e)[:200]
        print("실패:", status["error"])
    save("status.json", status)


if __name__ == "__main__":
    main()
