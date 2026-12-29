import datetime
import html
import json
import os
import re
import smtplib
import ssl
import urllib.parse
import urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

FEEDS = [
    ("H1", "https://www.inoreader.com/stream/user/1003833115/tag/H1%20-%20S%C3%A9curit%C3%A9%20de%20l%27IA/view/html?cs=m"),
    ("H2", "https://www.inoreader.com/stream/user/1003833115/tag/H2%20-%20Administration%20r%C3%A9seau/view/html?cs=m"),
    ("H3", "https://www.inoreader.com/stream/user/1003833115/tag/H3%20-%20Securite%20infra/view/html?cs=m"),
]

DEFAULT_WEBHOOK = "https://script.google.com/macros/s/AKfycbyInQWS0AqVt9GjVWOVO8pW80wyEMUEQKda5CVfJ3PY7BAMbm-LlIDY9_IVP7St59qL/exec"

BAD_PATTERNS = [
    "inoreader.com", "google.com", "twitter.com", "x.com", "facebook.com",
    "linkedin.com", "youtube.com", "/tag/", "/category/", "/author/", "/feed"
]

def clean_html(raw):
    txt = re.sub(r"<[^>]+>", " ", raw or "")
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()

def detect_lang(titre, url):
    txt = f"{titre} {url}".lower()
    fr_markers = [".fr", "anssi", "cert-fr", "lemagit", "ossir", "cnil", "cyber.gouv", "lemondeinformatique", "sécurité", "réseau", "vulnérabilité", "faille", "l'ia", "les ", "des ", "dans ", "pour "]
    return "FR (France)" if any(m in txt for m in fr_markers) else "EN (International)"

def fetch_url(url, timeout=12):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; VeilleBot3iL/1.0)"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")

def fetch_article_summary(url):
    try:
        page = fetch_url(url, timeout=10)
        for pattern in [
            r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:description["\']',
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']description["\']',
        ]:
            m = re.search(pattern, page, flags=re.IGNORECASE)
            if m:
                desc = clean_html(m.group(1))
                if len(desc) >= 45:
                    return desc[:340] + ("..." if len(desc) > 340 else "")

        paras = re.findall(r"<p[^>]*>(.*?)</p>", page, flags=re.IGNORECASE | re.DOTALL)
        good = [clean_html(p) for p in paras if len(clean_html(p)) >= 70]
        if good:
            joined = " ".join(good[:2])
            return joined[:340] + ("..." if len(joined) > 340 else "")
    except Exception:
        pass
    return "Consultez l'article complet via le bouton ci-dessous pour évaluer sa pertinence technique."

def parse_inoreader_html(html_text, horizon):
    items = []
    seen = set()
    for m in re.finditer(r'<a[^>]+href=["\'](https?://[^"\']+)["\'][^>]*>(.*?)</a>', html_text, flags=re.IGNORECASE | re.DOTALL):
        url = html.unescape(m.group(1)).strip()
        titre = clean_html(m.group(2))
        if not titre or len(titre) < 18 or url in seen:
            continue
        if any(b in url.lower() for b in BAD_PATTERNS):
            continue
        path = urllib.parse.urlparse(url).path.strip("/")
        if len(path) < 6:
            continue
        seen.add(url)
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "")
        items.append({
            "date": datetime.date.today().isoformat(),
            "horizon": horizon,
            "titre": titre,
            "source": f"Inoreader • {domain}",
            "url": url,
            "statut": "en_attente"
        })
    return items[:6]

def send_email(new_articles):
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    gmail_pass = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    webhook_base = os.environ.get("WEBHOOK_DECISION_URL", "").strip() or DEFAULT_WEBHOOK

    if not gmail_user or not gmail_pass or not new_articles:
        return

    blocks = []
    for art in new_articles:
        lang = detect_lang(art["titre"], art["url"])
        params_base = {
            "url": art["url"],
            "titre": art["titre"],
            "horizon": art["horizon"],
            "source": art["source"],
            "date": art["date"],
            "resume": art.get("resume", "")[:320],
        }
        url_valider = f"{webhook_base}?{urllib.parse.urlencode({**params_base, 'action': 'gardee'})}"
        url_decliner = f"{webhook_base}?{urllib.parse.urlencode({**params_base, 'action': 'rejetee'})}"

        blocks.append(f"""
        <div style="border:1px solid #d9dfe7;border-left:5px solid #0284c7;border-radius:10px;padding:16px;margin-bottom:16px;background:#ffffff;">
          <div style="font-size:12px;color:#586174;font-weight:600;margin-bottom:6px;">{art['horizon']} • {lang} • {art['date']}</div>
          <div style="font-size:16px;font-weight:700;color:#172033;margin-bottom:10px;">{html.escape(art['titre'])}</div>
          <div style="background:#f6f8fa;border-left:3px solid #94a3b8;padding:10px 12px;border-radius:6px;font-size:14px;color:#334155;margin-bottom:14px;">
            <strong>Synthèse de l'article :</strong> {html.escape(art.get('resume', ''))}
          </div>
          <div>
            <a href="{art['url']}" style="display:inline-block;background:#0284c7;color:#ffffff;text-decoration:none;font-weight:700;font-size:13px;padding:9px 14px;border-radius:6px;margin-right:6px;">1. Consulter l'article ↗</a>
            <a href="{url_valider}" style="display:inline-block;background:#1d7a3e;color:#ffffff;text-decoration:none;font-weight:700;font-size:13px;padding:9px 14px;border-radius:6px;margin-right:6px;">2. Valider (1 clic) ✓</a>
            <a href="{url_decliner}" style="display:inline-block;background:#dc2626;color:#ffffff;text-decoration:none;font-weight:700;font-size:13px;padding:9px 14px;border-radius:6px;">3. Décliner (1 clic) ✕</a>
          </div>
        </div>
        """)

    html_body = f"""
    <div style="font-family:'Segoe UI',Arial,sans-serif;max-width:640px;margin:auto;color:#172033;">
      <h2 style="margin-bottom:6px;">Nouvelles sources détectées dans Inoreader</h2>
      <p style="color:#586174;font-size:14px;margin-top:0;">Bonjour Joel, lis la synthèse sous chaque article puis clique en <strong>un seul clic</strong> sur <strong>Valider</strong> ou <strong>Décliner</strong> (mise à jour directe sans ouvrir GitHub) :</p>
      {''.join(blocks)}
    </div>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[Veille 3iL] {len(new_articles)} source(s) à valider ou décliner (H1/H2/H3)"
    msg["From"] = f"Veille Tech 3iL <{gmail_user}>"
    msg["To"] = gmail_user
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
        server.login(gmail_user, gmail_pass)
        server.sendmail(gmail_user, gmail_user, msg.as_string())

def main():
    with open("data.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    articles = data.get("articles", [])
    existing_urls = {a.get("url", "").strip() for a in articles}
    newly_added = []

    for horizon, feed_url in FEEDS:
        try:
            raw_html = fetch_url(feed_url, timeout=15)
            found = parse_inoreader_html(raw_html, horizon)
            for item in found:
                if item["url"] not in existing_urls:
                    item["resume"] = fetch_article_summary(item["url"])
                    articles.insert(0, item)
                    existing_urls.add(item["url"])
                    newly_added.append(item)
        except Exception as e:
            print(f"Erreur flux {horizon}: {e}")

    if newly_added:
        data["articles"] = articles
        with open("data.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        send_email(newly_added)
        print(f"{len(newly_added)} nouvel(aux) article(s) ajouté(s) et envoyé(s) par e-mail.")
    else:
        print("Aucun nouvel article détecté.")

if __name__ == "__main__":
    main()
