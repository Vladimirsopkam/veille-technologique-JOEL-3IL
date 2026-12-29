import json
import os
import re
import smtplib
import urllib.parse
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
REPO_URL = "https://github.com/Vladimirsopkam/veille-technologique-JOEL-3IL"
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
    fr_markers = [".fr", "anssi", "cert-fr", "lemagit", "ossir", "cnil", "cyber.gouv", "les ", "des ", "dans ", "pour ", "sécurité", "vulnérabilité", "réseau", "guide", "rapport", "avis"]
    is_fr = any(m in txt for m in fr_markers)
    return ("FR", "France") if is_fr else ("EN", "International")


def build_accepted_justification(horizon, title, lang):
    t = title.lower()
    if any(w in t for w in ["vulnérabilité", "faille", "cve", "cert-fr", "avis"]):
        if horizon == "H3":
            return f"Retenue (H3 • KPI K3 Qualité & K13 Source primaire) : Alerte officielle de sécurité sur « {title} » permettant d'anticiper les correctifs critiques sur les infrastructures exposées."
        if horizon == "H2":
            return f"Retenue (H2 • KPI K1 Pertinence & K3 Qualité) : Avis technique concernant « {title} », directement utile pour maintenir à jour et sécuriser l'équipement réseau."
        return f"Retenue (H1 • KPI K1 Pertinence & K13 Source primaire) : Bulletin de sécurité portant sur « {title} », permettant d'évaluer l'impact sur les briques logicielles liées aux services IA."
    if horizon == "H1":
        return f"Retenue (H1 • KPI K1 Pertinence & K10 Langue d'origine) : Publication sur « {title} » éclairant les risques concrets de sécurité, de fuite de données ou de gouvernance des systèmes d'IA."
    if horizon == "H2":
        return f"Retenue (H2 • KPI K1 Pertinence & K9 Utilisation) : Article consacré à « {title} », directement exploitable pour améliorer l'administration, la supervision ou l'automatisation réseau."
    return f"Retenue (H3 • KPI K1 Pertinence & K3 Qualité) : Publication sur « {title} » aidant à anticiper les exigences de résilience, de conformité NIS 2 et de protection des infrastructures."


def make_decision_links(art):
    payload = json.dumps({"url": art["url"], "titre": art["titre"], "horizon": art["horizon"]}, ensure_ascii=False)
    val_title = urllib.parse.quote(f"[VALIDER] {art['titre'][:70]}")
    rej_title = urllib.parse.quote(f"[DECLINER] {art['titre'][:70]}")
    body_enc = urllib.parse.quote(f"Action automatique de veille (ne pas modifier le bloc ci-dessous, cliquez simplement sur Submit new issue) :\n\n```json\n{payload}\n```")
    validate_url = f"{REPO_URL}/issues/new?title={val_title}&body={body_enc}"
    decline_url = f"{REPO_URL}/issues/new?title={rej_title}&body={body_enc}"
    return validate_url, decline_url


def send_gmail_digest(new_articles):
    if not GMAIL_APP_PASSWORD or not new_articles:
        return

    rows_html = ""
    for art in new_articles:
        val_url, dec_url = make_decision_links(art)
        rows_html += f"""
        <div style="border-left:4px solid #172033;padding:14px 16px;margin-bottom:18px;background:#f6f8fa;border-radius:4px;">
          <div style="font-size:12px;color:#586174;font-weight:bold;">{art.get('horizon')} • {art.get('langue')} ({art.get('origine')}) • {art.get('date')}</div>
          <h3 style="margin:6px 0;font-size:16px;color:#172033;">{art.get('titre')}</h3>
          <p style="margin:6px 0 12px;font-size:14px;color:#333;">{art.get('resume')}</p>
          <div>
            <a href="{art.get('url')}" style="display:inline-block;background:#0284c7;color:#fff;padding:8px 13px;text-decoration:none;border-radius:5px;font-size:13px;font-weight:bold;margin:0 6px 6px 0;">1. Consulter l'article ↗</a>
            <a href="{val_url}" style="display:inline-block;background:#1d7a3e;color:#fff;padding:8px 13px;text-decoration:none;border-radius:5px;font-size:13px;font-weight:bold;margin:0 6px 6px 0;">2. Valider (Ajouter aux retenues) ✓</a>
            <a href="{dec_url}" style="display:inline-block;background:#dc2626;color:#fff;padding:8px 13px;text-decoration:none;border-radius:5px;font-size:13px;font-weight:bold;margin:0 0 6px 0;">3. Décliner (Écarter) ✕</a>
          </div>
        </div>
        """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[Veille 3iL] {len(new_articles)} source(s) à valider ou décliner (H1/H2/H3)"
    msg["From"] = f"Veille Tech 3iL <{USER_EMAIL}>"
    msg["To"] = USER_EMAIL

    html_body = f"""
    <html><body style="font-family:Segoe UI,sans-serif;color:#172033;max-width:660px;margin:auto;">
      <h2>Nouvelles sources détectées dans Inoreader</h2>
      <p>Bonjour Joel, clique sur <strong>Consulter</strong> pour lire l'article, puis sur <strong>Valider</strong> ou <strong>Décliner</strong> (et clique sur le bouton vert <em>Submit new issue</em> sur la page GitHub qui s'ouvre pour enregistrer ton choix sur le site) :</p>
      {rows_html}
    </body></html>
    """
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
        server.login(USER_EMAIL, GMAIL_APP_PASSWORD)
        server.sendmail(USER_EMAIL, [USER_EMAIL], msg.as_string())
    print(f"SUCCES GMAIL : E-mail envoyé avec {len(new_articles)} article(s).")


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
        for b in blocks[:20]:
            m_link = re.search(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', b, re.S)
            m_desc = re.search(r'<div class="article_content"[^>]*>(.*?)</div>', b, re.S)
            if m_link:
                raw_entries.append((unescape(m_link.group(1)).strip(), clean_tags(m_link.group(2)), clean_tags(m_desc.group(1))[:260] if m_desc else ""))
    else:
        for raw_href, raw_title in re.findall(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', html, re.S)[:25]:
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
            "statut": "en_attente",
            "resume": desc or "Nouvel article remonté depuis ton dossier thématique Inoreader.",
            "justification": build_accepted_justification(horizon, title, lang),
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
        print(f"{len(newly_added)} nouvelle(s) source(s) ajoutée(s) en attente.")
        send_gmail_digest(newly_added)
    else:
        print("Aucune nouvelle source dans Inoreader.")


if __name__ == "__main__":
    main()
