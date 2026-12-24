#!/usr/bin/env python3
"""Country news index (headline, date, source, link only) from Google News RSS."""
import argparse, datetime as dt, email.utils, html, json, pathlib, re, time
import urllib.parse, urllib.request, xml.etree.ElementTree as ET

# folder, label, hl, gl, ceid, search word in the local language
COUNTRIES = [
    ("Japan", "日本", "ja", "JP", "JP:ja", "日本"),
    ("Afghanistan", "Afghanistan", "fa", "AF", "AF:fa", "افغانستان"),
    ("Austria", "Österreich", "de", "AT", "AT:de", "Österreich"),
    ("Brazil", "Brasil", "pt-BR", "BR", "BR:pt-419", "Brasil"),
    ("Cambodia", "Cambodia", "en", "KH", "KH:en", "Cambodia"),
    ("China", "中国", "zh-CN", "CN", "CN:zh-Hans", "中国"),
    ("Egypt", "مصر", "ar", "EG", "EG:ar", "مصر"),
    ("France", "France", "fr", "FR", "FR:fr", "France"),
    ("Germany", "Deutschland", "de", "DE", "DE:de", "Deutschland"),
    ("India", "India", "en-IN", "IN", "IN:en", "India"),
    ("Iran", "ایران", "fa", "IR", "IR:fa", "ایران"),
    ("Israel", "ישראל", "he", "IL", "IL:he", "ישראל"),
    ("Italy", "Italia", "it", "IT", "IT:it", "Italia"),
    ("Malaysia", "Malaysia", "ms-MY", "MY", "MY:ms", "Malaysia"),
    ("Myanmar", "Myanmar", "en", "MM", "MM:en", "Myanmar"),
    ("Netherlands", "Nederland", "nl", "NL", "NL:nl", "Nederland"),
    ("Philippines", "Philippines", "en-PH", "PH", "PH:en", "Philippines"),
    ("Poland", "Polska", "pl", "PL", "PL:pl", "Polska"),
    ("Russia", "Россия", "ru", "RU", "RU:ru", "Россия"),
    ("South-Africa", "South Africa", "en-ZA", "ZA", "ZA:en", "South Africa"),
    ("South-Korea", "한국", "ko", "KR", "KR:ko", "한국"),
    ("Spain", "España", "es", "ES", "ES:es", "España"),
    ("Switzerland", "Schweiz", "de", "CH", "CH:de", "Schweiz"),
    ("Taiwan", "台灣", "zh-TW", "TW", "TW:zh-Hant", "台灣"),
    ("Tajikistan", "Таджикистан", "ru", "RU", "RU:ru", "Таджикистан"),
    ("Thailand", "ประเทศไทย", "th", "TH", "TH:th", "ประเทศไทย"),
    ("Ukraine", "Україна", "uk", "UA", "UA:uk", "Україна"),
    ("United-Kingdom", "United Kingdom", "en-GB", "GB", "GB:en", "UK"),
    ("United-States", "United States", "en-US", "US", "US:en", "United States"),
    ("Vietnam", "Việt Nam", "vi", "VN", "VN:vi", "Việt Nam"),
]
ROOT = pathlib.Path("news")
LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) \[.*\]\((\S+)\)")
failures = 0
streak = 0


def clean(s):
    s = " ".join((s or "").split())
    return html.escape(s, quote=False).replace("[", "［").replace("]", "］").replace("|", "｜")


def fetch(url):
    """Return [(date, link, markdown line)]; [] on failure."""
    global failures, streak
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 news-index"})
            with urllib.request.urlopen(req, timeout=30) as r:
                root = ET.fromstring(r.read())
            break
        except Exception as e:
            err = e
            time.sleep(10 * (attempt + 1))
    else:
        failures += 1
        streak += 1
        print("fetch failed:", type(err).__name__, err)
        return []
    streak = 0
    out = []
    for item in root.iter("item"):
        link = item.findtext("link", "")
        source = item.findtext("source", "")
        title = item.findtext("title", "")
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3]
        try:
            date = email.utils.parsedate_to_datetime(item.findtext("pubDate")).date().isoformat()
        except Exception:
            continue
        if link.startswith("https://") and not re.search(r"[\s()]", link) and title:
            out.append((date, link, f"- {date} [{clean(title)}]({link}) — {clean(source)}"))
    return out


def feed(c, query=None):
    params = {"hl": c[2], "gl": c[3], "ceid": c[4]}
    path = "rss"
    if query:
        path, params["q"] = "rss/search", query
    time.sleep(1.5)
    return fetch(f"https://news.google.com/{path}?" + urllib.parse.urlencode(params))


def read(path):
    rows = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            m = LINE.match(line)
            if m:
                rows[m[2]] = (m[1], m[2], line)
    return rows


def day_label(c, day):
    """Heading text for a date; also its GitHub anchor."""
    if c[0] == "Japan":
        y, m, d = map(int, day.split("-"))
        return f"{y}年{m}月{d}日"
    return day


def save(c, items):
    """Merge items into monthly pages, grouped by day. Entries are never removed."""
    by_month = {}
    for it in items:
        by_month.setdefault(it[0][:7], []).append(it)
    ja = c[0] == "Japan"
    for month, new in by_month.items():
        path = ROOT / c[0] / f"{month}.md"
        rows = read(path)
        for it in new:
            rows.setdefault(it[1], it)
        path.parent.mkdir(parents=True, exist_ok=True)
        days = {}
        for r in sorted(rows.values(), reverse=True):
            days.setdefault(r[0], []).append(r[2])
        picker = " ・ ".join(
            f"[{int(d[8:])}{'日' if ja else ''}](#{day_label(c, d)})" for d in sorted(days))
        text = [f"# {c[1]} {month}", "", nav(c), "",
                ("**日付を選ぶ:** " if ja else "**Pick a day / 日付を選ぶ:** ") + picker]
        for d, lines in days.items():
            text += ["", f"## {day_label(c, d)}", ""] + lines
        path.write_text("\n".join(text) + "\n", encoding="utf-8")


def nav(c):
    if c[0] == "Japan":
        return "[← 日本の最新ニュース](README.md) ｜ [国一覧](../README.md)"
    return "[← Latest](README.md) ｜ [Countries / 国一覧](../README.md)"


def backfill(c, months):
    """Search past months in three windows each, to cover more days."""
    today = dt.date.today()
    first = today.replace(day=1)
    for n in range(months + 1):
        start = first if n == 0 else (first - dt.timedelta(days=1)).replace(day=1)
        end = (start + dt.timedelta(days=32)).replace(day=1)
        have = [r[0] for r in read(ROOT / c[0] / f"{start:%Y-%m}.md").values()]
        cuts = [start, start.replace(day=11), start.replace(day=21), end]
        for a, b in zip(cuts, cuts[1:]):
            if months and a <= today and sum(a.isoformat() <= d < b.isoformat() for d in have) < 15:
                items = feed(c, f"{c[5]} after:{a - dt.timedelta(days=1)} before:{b}")
                save(c, [i for i in items if a.isoformat() <= i[0] < b.isoformat()])
        first = start


def backfill_year(c, year):
    """One year, newest month first. Safe to rerun: filled months are skipped."""
    today = dt.date.today()
    for month in range(12, 0, -1):
        start = dt.date(year, month, 1)
        if start > today:
            continue
        end = (start + dt.timedelta(days=32)).replace(day=1)
        have = [r[0] for r in read(ROOT / c[0] / f"{start:%Y-%m}.md").values()]
        recent = (today - start).days < 3 * 366
        cuts = [start, start.replace(day=11), start.replace(day=21), end] if recent else [start, end]
        for a, b in zip(cuts, cuts[1:]):
            if a > today or sum(a.isoformat() <= d < b.isoformat() for d in have) >= (15 if recent else 5):
                continue
            items = feed(c, f"{c[5]} after:{a - dt.timedelta(days=1)} before:{b}")
            items = [i for i in items if a.isoformat() <= i[0] < b.isoformat()]
            save(c, items if recent else items[:60])
            if streak >= 8:
                raise SystemExit("too many failed requests in a row; rerun later")


VIEWER = "https://aon-co-jp.github.io/open-english-news-archive/"


JA_NAMES = dict(zip([c[0] for c in COUNTRIES], ['日本', 'アフガニスタン', 'オーストリア', 'ブラジル', 'カンボジア', '中国', 'エジプト', 'フランス', 'ドイツ', 'インド', 'イラン', 'イスラエル', 'イタリア', 'マレーシア', 'ミャンマー', 'オランダ', 'フィリピン', 'ポーランド', 'ロシア', '南アフリカ', '韓国', 'スペイン', 'スイス', '台湾', 'タジキスタン', 'タイ', 'ウクライナ', 'イギリス', 'アメリカ', 'ベトナム']))


def country_name(c, lang):
    return JA_NAMES[c[0]] if lang == "ja" else c[0].replace("-", " ")


def country_page(c, months, latest, lang):
    ja = lang == "ja"
    text = [f"# {country_name(c, lang)}{'のニュース' if ja else ' News'}", "",
            "**メニュー / Menu:** [日本語](README.ja.md) | [English](README.en.md)", "",
            f"[← {'国一覧' if ja else 'Countries'}](../README.{lang}.md)", "",
            f"[📅 {'カレンダーで年・月・日を選んで読む' if ja else 'Pick year, month and day in the calendar viewer'}]"
            f"({VIEWER}?l={lang}&c={c[0]})", "",
            "## 年・月・日を選ぶ" if ja else "## Pick year, month, day"]
    years = {}
    for m in months:
        years.setdefault(m[:4], []).append(m)
    for n, (y, ms) in enumerate(years.items()):
        text += ["", "<details open>" if n == 0 else "<details>",
                 f"<summary><b>{y}{'年' if ja else ''}</b></summary>", ""]
        for m in ms:
            days = sorted({r[0] for r in read(ROOT / c[0] / f"{m}.md").values()})
            links = " ".join(f"[{int(d[8:])}{'日' if ja else ''}]({m}.md#{day_label(c, d)})" for d in days)
            name = f"{int(m[5:])}月" if ja else dt.date(2000, int(m[5:]), 1).strftime("%b")
            text.append(f"- **[{name}]({m}.md)**: {links}")
        text += ["", "</details>"]
    text += ["", "## 最新の見出し" if ja else "## Latest headlines", ""] + latest
    return "\n".join(text) + "\n"


def index_page(index, lang, prefix):
    ja = lang == "ja"
    head = ["# 国別ニュース（1995年〜）" if ja else "# News by country (since 1995)", "",
            f"**メニュー / Menu:** [日本語]({prefix}README.ja.md) | [English]({prefix}README.en.md)", "",
            ("国を選び、次に年・月・日を選んでください。記事はその国の言葉で表示されます。"
             "見出し・日付・配信元・リンクのみ、毎日自動更新（出典: Google News RSS）。2000年より前の記事は少なめです。") if ja else
            ("Pick a country, then a year, month and day. Articles are shown in that country's language. "
             "Headlines, dates, sources and links only, updated daily (source: Google News RSS). Coverage before 2000 is sparse."), "",
            f"**[📅 {'カレンダーで日付を選んで読む' if ja else 'Calendar viewer'}]({VIEWER}?l={lang})**", ""]
    return "\n".join(head + [f"- [{country_name(c, lang)}]({prefix}{c[0]}/README.{lang}.md)" for c in index]) + "\n"


def pages():
    index = []
    for c in COUNTRIES:
        months = sorted((p.stem for p in (ROOT / c[0]).glob("????-??.md")), reverse=True)
        if not months:
            continue
        latest = []
        for m in months:
            latest += sorted(read(ROOT / c[0] / f"{m}.md").values(), reverse=True)
            if len(latest) >= 50:
                break
        latest = [r[2] for r in latest[:50]]
        for lang in ("ja", "en"):
            (ROOT / c[0] / f"README.{lang}.md").write_text(country_page(c, months, latest, lang), encoding="utf-8")
        default = "ja" if c[0] == "Japan" else "en"
        (ROOT / c[0] / "README.md").write_text(country_page(c, months, latest, default), encoding="utf-8")
        index.append(c)

    for lang in ("ja", "en"):
        (ROOT / f"README.{lang}.md").write_text(index_page(index, lang, ""), encoding="utf-8")
    both = lambda prefix: index_page(index, "ja", prefix) + "\n---\n\n" + index_page(index, "en", prefix)
    (ROOT / "README.md").write_text(both(""), encoding="utf-8")
    wiki = pathlib.Path("wiki/Home.md")
    if wiki.parent.is_dir():
        wiki.write_text(both("../news/"), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill-months", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--year", type=int, help="backfill one year (use with --only)")
    ap.add_argument("--pages-only", action="store_true")
    ap.add_argument("--list", action="store_true", help="print country folders as JSON")
    a = ap.parse_args()
    if a.list:
        print(json.dumps([c[0] for c in COUNTRIES]))
        return
    if a.pages_only:
        pages()
        return
    if a.year:
        for c in COUNTRIES:
            if not a.only or c[0] == a.only:
                backfill_year(c, a.year)
                print(c[0], a.year, "failed requests:", failures, flush=True)
        return
    got = 0
    for c in COUNTRIES:
        if a.only and c[0] != a.only:
            continue
        # Tajikistan has no own Google News edition: the top feed would be Russia's
        items = ([] if c[0] == "Tajikistan" else feed(c)) + feed(c, f"{c[5]} when:2d")
        got += len(items)
        save(c, items)
        backfill(c, a.backfill_months)
        print(c[0], len(items), flush=True)
    pages()
    print("failed requests:", failures)
    if got == 0:
        raise SystemExit("no news fetched at all")


if __name__ == "__main__":
    main()
