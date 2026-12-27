import json
import re
import urllib.request
from datetime import datetime
from html import unescape

INOREADER_HTML_CLIPS = {
    "H1": "https://www.inoreader.com/stream/user/1003657698/tag/H1%20%E2%80%93%20S%C3%A9curit%C3%A9%20de%20l%E2%80%99IA/view/html?cs=m",
    "H2": "https://www.inoreader.com/stream/user/1003657698/tag/H2%20%E2%80%93%20Administration%20r%C3%A9seau/view/html?cs=m",
    "H3": "https://www.inoreader.com/stream/user/1003657698/tag/H3%20-%20Securite%20infra/view/html?cs=m",
}

DATA_FILE = "data.json"


def load_existing():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"articles": []}


def clean_tags(raw_html):
    text = re.sub(r"<[^>]+>", " ", raw_html)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def fetch_html_clip(horizon, url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; VeilleBot-3iL/1.0)"
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    items = []
    # Extraction des blocs complets générés par Inoreader HTML clip
    blocks = re.findall(
        r'<div class="article_title"[^>]*>.*?</div>\s*<div class="article_content"[^>]*>.*?</div>',
        html,
        re.S,
    )

    if blocks:
        for b in blocks[:10]:
            m_link = re.search(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', b, re.S)
            m_desc = re.search(r'<div class="article_content"[^>]*>(.*?)</div>', b, re.S)
            if not m_link:
                continue
            href = unescape(m_link.group(1)).strip()
            title = clean_tags(m_link.group(2))
            desc = clean_tags(m_desc.group(1))[:280] if m_desc else ""
            if len(title) > 8 and "inoreader.com" not in href:
                items.append({
                    "horizon": horizon,
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "source": f"Inoreader ({horizon})",
                    "titre": title,
                    "url": href,
                    "resume": desc or "Publication collectée automatiquement depuis mon flux thématique Inoreader.",
                    "justification": f"Retenue ({horizon}) : Source collectée en temps réel depuis mon dossier Inoreader {horizon}.",
                })
        return items

    # Secours si Inoreader renvoie le format HTML simplifié (?cs=m)
    links = re.findall(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', html, re.S)
    for raw_href, raw_title in links[:10]:
        href = unescape(raw_href).strip()
        if "inoreader.com" in href:
            continue
        title = clean_tags(raw_title)
        if len(title) > 10:
            items.append({
                "horizon": horizon,
                "date": datetime.now().strftime("%Y-%m-%d"),
                "source": f"Inoreader ({horizon})",
                "titre": title,
                "url": href,
                "resume": "Publication collectée automatiquement depuis mon flux thématique Inoreader.",
                "justification": f"Retenue ({horizon}) : Source collectée en temps réel depuis mon dossier Inoreader {horizon}.",
            })
    return items


def main():
    data = load_existing()
    if "articles" not in data or not isinstance(data["articles"], list):
        data["articles"] = []

    existing_urls = {a.get("url") for a in data["articles"]}
    added = 0

    for horizon, clip_url in INOREADER_HTML_CLIPS.items():
        try:
            fetched = fetch_html_clip(horizon, clip_url)
        except Exception as exc:
            print(f"Erreur lecture {horizon} : {exc}")
            continue

        for art in fetched:
            if art["url"] and art["url"] not in existing_urls:
                data["articles"].insert(0, art)
                existing_urls.add(art["url"])
                added += 1

    if added > 0:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"{added} nouvelle(s) source(s) ajoutée(s) depuis Inoreader.")
    else:
        print("Aucune nouvelle source à ajouter.")


if __name__ == "__main__":
    main()
