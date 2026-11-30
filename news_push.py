"""Codzienne "Fakty": buduje stronę-aplikację z newsami dnia i wysyła jedno powiadomienie o 19:00."""
import os, re, sys, html, json, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Warsaw")
MONTHS = ["stycznia","lutego","marca","kwietnia","maja","czerwca","lipca",
          "sierpnia","września","października","listopada","grudnia"]
DAYS = ["poniedziałek","wtorek","środa","czwartek","piątek","sobota","niedziela"]
PER_SECTION = 6

SECTIONS = [
    ("🇵🇱 Polska i polityka", [
        ("Polsat News", "https://www.polsatnews.pl/rss/polska.xml"),
        ("TVN24", "https://tvn24.pl/najwazniejsze.xml"),
        ("Rzeczpospolita", "https://www.rp.pl/rss_main"),
    ], None),
    ("🌍 Świat i wojny", [
        ("Polsat News", "https://www.polsatnews.pl/rss/swiat.xml"),
        ("BBC", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ], None),
    ("💹 Gospodarka i trading", [
        ("Polsat News", "https://www.polsatnews.pl/rss/biznes.xml"),
        ("Puls Biznesu", "https://www.pb.pl/rss/najnowsze.xml"),
        ("Bankier", "https://www.bankier.pl/rss/wiadomosci.xml"),
    ], None),
    ("🏀 NBA", [
        ("ESPN", "https://www.espn.com/espn/rss/nba/news"),
    ], ["morant"]),  # newsy o Morancie na górze, potem reszta NBA
]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return ET.fromstring(r.read())

def clean(s, n=170):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"

def items(source, url):
    out, cutoff = [], datetime.now(timezone.utc) - timedelta(hours=24)
    try:
        for it in fetch(url).iter("item"):
            title = clean(it.findtext("title"), 200)
            if not title:
                continue
            try:
                dt = parsedate_to_datetime(it.findtext("pubDate"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                if dt < cutoff:
                    continue
            except Exception:
                dt = datetime.now(timezone.utc)
            out.append(dict(title=title, link=(it.findtext("link") or "").strip(),
                            desc=clean(it.findtext("description")), source=source, dt=dt))
    except Exception as e:
        print("Błąd feedu", url, e)
    return out

def collect():
    result = []
    for name, feeds, keys in SECTIONS:
        pool = []
        for src, url in feeds:
            pool += items(src, url)
        pool.sort(key=lambda x: x["dt"], reverse=True)
        seen, uniq = set(), []
        for x in pool:
            k = x["title"].lower()
            if k not in seen:
                seen.add(k); uniq.append(x)
        if keys:
            top = [x for x in uniq if any(k in (x["title"] + x["desc"]).lower() for k in keys)]
            rest = [x for x in uniq if x not in top]
            uniq = top + rest
            limit = 4
        else:
            limit = PER_SECTION
        if uniq:
            result.append((name, uniq[:limit]))
    return result

def esc(s): return html.escape(s, quote=True)

def render(data, now):
    date = f"{DAYS[now.weekday()].capitalize()}, {now.day} {MONTHS[now.month-1]} {now.year}"
    parts = []
    for name, lst in data:
        cards = "".join(
            f'<a class="c" href="{esc(x["link"])}"><div class="t">{esc(x["title"])}</div>'
            + (f'<div class="d">{esc(x["desc"])}</div>' if x["desc"] else "")
            + f'<div class="s">{esc(x["source"])} · {x["dt"].astimezone(TZ):%H:%M}</div></a>'
            for x in lst)
        parts.append(f"<h2>{esc(name)}</h2>{cards}")
    icon = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E"
            "%3Crect width='100' height='100' rx='20' fill='%23c8102e'/%3E"
            "%3Ctext x='50' y='68' font-size='56' text-anchor='middle' fill='white' font-family='Arial' font-weight='bold'%3EF%3C/text%3E%3C/svg%3E")
    manifest = {"name": "Fakty dnia", "short_name": "Fakty", "start_url": "./", "display": "standalone",
                "background_color": "#0e0e10", "theme_color": "#c8102e",
                "icons": [{"src": icon, "sizes": "512x512", "type": "image/svg+xml"}]}
    return manifest, f"""<!doctype html><html lang="pl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#c8102e"><link rel="manifest" href="manifest.json">
<link rel="apple-touch-icon" href="{icon}"><title>Fakty dnia</title><style>
:root{{--bg:#0e0e10;--card:#1a1a1e;--tx:#f2f2f2;--mu:#9a9aa3;--ac:#c8102e}}
@media(prefers-color-scheme:light){{:root{{--bg:#f4f4f6;--card:#fff;--tx:#111;--mu:#666}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--tx);font-family:system-ui,-apple-system,sans-serif;
padding:env(safe-area-inset-top) 14px calc(env(safe-area-inset-bottom) + 20px);max-width:720px;margin:auto}}
header{{padding:18px 0 6px;border-bottom:3px solid var(--ac)}}header b{{font-size:26px;letter-spacing:-.5px}}
header span{{color:var(--ac)}}header div{{color:var(--mu);font-size:14px;margin-top:2px}}
h2{{font-size:18px;margin:26px 0 10px}}
.c{{display:block;background:var(--card);border-radius:12px;padding:12px 14px;margin-bottom:10px;color:inherit;text-decoration:none}}
.t{{font-weight:650;font-size:16px;line-height:1.3}}.d{{color:var(--mu);font-size:14px;margin-top:5px;line-height:1.35}}
.s{{color:var(--ac);font-size:12px;margin-top:7px}}</style></head><body>
<header><b>FAKTY<span>.</span>dnia</b><div>{esc(date)} · wydanie 19:00</div></header>
{"".join(parts)}</body></html>"""

def build():
    now = datetime.now(TZ)
    data = collect()
    manifest, page = render(data, now)
    os.makedirs("site", exist_ok=True)
    open("site/index.html", "w", encoding="utf-8").write(page)
    json.dump(manifest, open("site/manifest.json", "w"))
    json.dump({"title": f"🗞️ Fakty dnia – {now.day} {MONTHS[now.month-1]}",
               "body": "\n".join(f"• {lst[0]['title']}" for _, lst in data[:3])},
              open("site/notif.json", "w", encoding="utf-8"), ensure_ascii=False)
    # notif.json nie powinien być publiczny
    os.replace("site/notif.json", "notif.json")

def notify():
    topic = os.environ["NTFY_TOPIC"]
    repo = os.environ["GITHUB_REPOSITORY"]
    owner, name = repo.split("/")
    url = f"https://{owner.lower()}.github.io/{name}/"
    n = json.load(open("notif.json", encoding="utf-8"))
    req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=n["body"].encode("utf-8"),
        headers={"Title": n["title"].encode("utf-8"), "Click": url, "Tags": "newspaper"})
    urllib.request.urlopen(req, timeout=20)

def gate():
    go = os.environ.get("FORCE") == "1" or datetime.now(TZ).hour == 19
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write(f"go={'true' if go else 'false'}\n")

if __name__ == "__main__":
    {"gate": gate, "build": build, "notify": notify}[sys.argv[1]]()
