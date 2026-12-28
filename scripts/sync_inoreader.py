import json
import os
import re
import smtplib
import urllib.request
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import unescape

INOREADER_HTML_CLIPS = {
    "H1": "https://www.inoreader.com/stream/user/1003657698/tag/H1%20%E2%80%93%20S%C3%A9curit%C3%A9%20de%20l%E2%80%99IA/view/html?cs=m",
    "H2": "https://www.inoreader.com/stream/user/1003657698/tag/H2%20%E2%80%93%20Administration%20r%C3%A9seau/view/html?cs=m",
    "H3": "https://www.inoreader.com/stream/user/1003657698/tag/H3%20-%20Securite%20infra/view/html?cs=m",
}

DATA_FILE = "data.json"
USER_EMAIL = "vladimirjoel002@gmail.com"
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "").strip()


def load_existing():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"articles": []}


def clean_tags(raw_html):
    text = re.sub(r"<[^>]+>", " ", raw_html)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def detect_lang_and_origin(title, url, source):
    txt = f"{title} {url} {source}".lower()
    fr_markers = [".fr", "anssi", "cert-fr", "lemagit", "ossir", "cnil", "cyber.gouv", "les ", "des ", "dans ", "pour ", "sécurité", "vulnérabilité"]
    is_fr = any(m in txt for m in fr_markers)
    return ("FR", "France") if is_fr else ("EN", "International")


def build_pedagogical_justification(horizon, title, desc, lang):
    t = title.lower()
    sujet = desc[:160].rstrip(".") if desc and "Synthèse extraite" not in desc else title
    lang_info = "De plus, cette source est directement en français, ce qui évite tout biais de traduction (KPI K10)." if lang == "FR" else "Bien qu'en langue originale anglaise (KPI K10), elle apporte une référence technique indispensable."

    if horizon == "H1":
        if any(w in t for w in ["prompt", "injection", "agent", "rag", "owasp", "llm"]):
            return (
                f"J'ai retenu cette source par rapport au KPI K1 (Pertinence) et au KPI K9 (Utilisation concrète), "
                f"parce qu'elle décrit « {sujet} » et montre comment protéger concrètement les assistants d'IA d'entreprise contre les manipulations et fuites de données (thème H1). {lang_info}"
            )
        return (
            f"J'ai retenu cette source par rapport au KPI K1 (Pertinence) et au KPI K3 (Qualité de la source), "
            f"parce qu'elle décrit « {sujet} » et aide à sécuriser le déploiement des outils d'IA face aux nouvelles vulnérabilités techniques (thème H1). {lang_info}"
        )

    if horizon == "H2":
        if any(w in t for w in ["ansible", "netops", "automat", "zabbix", "supervis"]):
            return (
                f"J'ai retenu cette source par rapport au KPI K1 (Pertinence) et au KPI K9 (Utilisation concrète), "
                f"parce qu'elle décrit « {sujet} » et explique comment automatiser la supervision réseau pour réduire les pannes et erreurs humaines au quotidien (thème H2). {lang_info}"
            )
        return (
            f"J'ai retenu cette source par rapport au KPI K3 (Qualité de la source) et au KPI K5 (Fraîcheur), "
            f"parce qu'elle décrit « {sujet} » et constitue une information technique directement exploitable pour l'administration et la maintenance des réseaux (thème H2). {lang_info}"
        )

    return (
        f"J'ai retenu cette source par rapport au KPI K1 (Pertinence), au KPI K3 (Qualité de la source) et au KPI K13 (Source primaire), "
        f"parce qu'elle décrit « {sujet} » et éclaire les mesures techniques et réglementaires (directive NIS 2, référentiel ANSSI) indispensables à la protection des infrastructures critiques (thème H3). {lang_info}"
    )


def send_gmail_digest(new_articles):
    if not GMAIL_APP_PASSWORD:
        print("ERREUR : Secret GMAIL_APP_PASSWORD manquant dans GitHub Settings.")
        return
    if not new_articles:
        print("Aucun nouvel article à envoyer par mail.")
        return

    rows_html = ""
    for art in new_articles:
        rows_html += f"""
        <div style="border-left:4px solid #172033;padding:12px 16px;margin-bottom:16px;background:#f6f8fa;">
          <div style="font-size:12px;color:#586174;font-weight:bold;">{art.get('horizon')} • {art.get('langue')} ({art.get('origine')}) • {art.get('date')}</div>
          <h3 style="margin:6px 0;font-size:16px;color:#172033;">{art.get('titre')}</h3>
          <p style="margin:6px 0;font-size:14px;color:#333;">{art.get('resume')}</p>
          <p style="margin:6px 0;font-size:13px;color:#1d7a3e;"><strong>Pourquoi j'ai retenu cette source :</strong> {art.get('justification')}</p>
          <div style="margin-top:10px;">
            <a href="{art.get('url')}" style="background:#1d7a3e;color:#fff;padding:8px 14px;text-decoration:none;border-radius:5px;font-size:13px;font-weight:bold;margin-right:8px;">✓ Lire l'article original</a>
            <a href="https://vladimirsopkam.github.io/veille-technologique-JOEL-3IL/#sources" style="background:#172033;color:#fff;padding:8px 14px;text-decoration:none;border-radius:5px;font-size:13px;font-weight:bold;">Gérer sur mon site de veille</a>
          </div>
        </div>
        """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[Veille 3iL] {len(new_articles)} nouvelle(s) source(s) collectée(s) (H1/H2/H3)"
    msg["From"] = f"Veille Tech 3iL <{USER_EMAIL}>"
    msg["To"] = USER_EMAIL

    html_body = f"""
    <html><body style="font-family:Segoe UI,sans-serif;color:#172033;max-width:650px;margin:auto;">
      <h2>Nouvelles sources détectées dans Inoreader</h2>
      <p>Bonjour Joel, voici les nouveaux articles collectés automatiquement sur tes flux thématiques :</p>
      {rows_html}
    </body></html>
    """
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
            server.login(USER_EMAIL, GMAIL_APP_PASSWORD)
            server.sendmail(USER_EMAIL, [USER_EMAIL], msg.as_string())
        print(f"SUCCES GMAIL : E-mail envoyé à {USER_EMAIL}.")
    except Exception as exc:
        print(f"ERREUR GMAIL SMTP : {exc}")


def is_valid_article(href, title):
    if "inoreader.com" in href or len(title) < 22:
        return False
    clean_path = re.sub(r"^https?://[^/]+/?", "", href).strip("/")
    if not clean_path or clean_path.startswith("forums/"):
        return False
    return True


def fetch_html_clip(horizon, url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; VeilleBot-3iL/1.0)"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    items = []
    blocks = re.findall(r'<div class="article_title"[^>]*>.*?</div>\s*<div class="article_content"[^>]*>.*?</div>', html, re.S)
    raw_entries = []

    if blocks:
        for b in blocks[:8]:
            m_link = re.search(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', b, re.S)
            m_desc = re.search(r'<div class="article_content"[^>]*>(.*?)</div>', b, re.S)
            if m_link:
                raw_entries.append((unescape(m_link.group(1)).strip(), clean_tags(m_link.group(2)), clean_tags(m_desc.group(1))[:260] if m_desc else ""))
    else:
        for raw_href, raw_title in re.findall(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', html, re.S)[:12]:
            raw_entries.append((unescape(raw_href).strip(), clean_tags(raw_title), ""))

    for href, title, desc in raw_entries:
        if not is_valid_article(href, title):
            continue
        lang, origin = detect_lang_and_origin(title, href, horizon)
        items.append({
            "horizon": horizon,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "source": f"Inoreader • Flux {horizon}",
            "langue": lang,
            "origine": origin,
            "titre": title,
            "url": href,
            "resume": desc or "Synthèse extraite automatiquement depuis mon flux thématique Inoreader.",
            "justification": build_pedagogical_justification(horizon, title, desc, lang),
        })
    return items


def main():
    data = load_existing()
    if "articles" not in data or not isinstance(data["articles"], list):
        data["articles"] = []

    existing_urls = {a.get("url") for a in data["articles"]}
    newly_added = []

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
                newly_added.append(art)

    if newly_added:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"{len(newly_added)} nouvelle(s) source(s) ajoutée(s).")
        send_gmail_digest(newly_added)
    else:
        print("Aucune nouvelle source — envoi d'un test Gmail avec la dernière source.")
        if data["articles"]:
            send_gmail_digest([data["articles"][0]])


if __name__ == "__main__":
    main()
