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
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def load_existing():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"articles": []}


def clean_tags(raw_html):
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw_html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def detect_lang_and_origin(title, url, source):
    txt = f"{title} {url} {source}".lower()
    fr_markers = [".fr", "anssi", "cert-fr", "lemagit", "ossir", "cnil", "cyber.gouv", "lemondeinformatique", "les ", "des ", "dans ", "pour ", "sécurité", "vulnérabilité", "réseau", "guide", "rapport", "avis"]
    is_fr = any(m in txt for m in fr_markers)
    return ("FR", "France") if is_fr else ("EN", "International")


def fetch_article_summary(url, fallback_desc=""):
    """Extrait une synthèse réelle depuis les métadonnées ou les premiers paragraphes de l'article."""
    if fallback_desc and len(fallback_desc) >= 90 and "inoreader" not in fallback_desc.lower():
        return fallback_desc[:340].rsplit(" ", 1)[0] + "..." if len(fallback_desc) > 340 else fallback_desc

    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=12) as resp:
            page = resp.read().decode("utf-8", errors="ignore")

        # 1. Chercher og:description ou meta name="description"
        for pattern in [
            r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:description["\']',
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']description["\']',
        ]:
            m = re.search(pattern, page, re.I)
            if m:
                desc = clean_tags(m.group(1))
                if len(desc) >= 70:
                    return desc[:360].rsplit(" ", 1)[0] + "..." if len(desc) > 360 else desc

        # 2. Sinon extraire les 2 premiers vrais paragraphes <p> de l'article
        paragraphs = [clean_tags(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", page, re.S | re.I)]
        good_p = [p for p in paragraphs if len(p) >= 85 and not any(bad in p.lower() for bad in ["cookie", "abonnez-vous", "newsletter", "javascript", "connexion", "droits réservés"])]
        if good_p:
            combined = " ".join(good_p[:2])
            return combined[:360].rsplit(" ", 1)[0] + "..." if len(combined) > 360 else combined
    except Exception:
        pass

    return fallback_desc if fallback_desc else "Résumé indisponible automatiquement (protection anti-robot sur le site source) — cliquez sur « Consulter l'article » pour le lire."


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
          <h3 style="margin:6px 0 8px;font-size:16px;color:#172033;">{art.get('titre')}</h3>
          <p style="margin:0 0 14px;font-size:14px;line-height:1.55;color:#1e293b;background:#ffffff;padding:10px 12px;border-radius:4px;border:1px solid #e2e8f0;">
            <strong>Synthèse de l'article :</strong> {art.get('resume')}
          </p>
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
      <p>Bonjour Joel, lis la synthèse sous chaque article puis clique sur <strong>Consulter</strong>, <strong>Valider</strong> ou <strong>Décliner</strong> :</p>
      {rows_html}
    </body></html>
    """
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
        server.login(USER_EMAIL, GMAIL_APP_PASSWORD)
        server.sendmail(USER_EMAIL, [USER_EMAIL], msg.as_string())
    print(f"SUCCES GMAIL : E-mail envoyé avec {len(new_articles)} synthèse(s).")


def is_valid_article(href, title):
    if "inoreader.com" in href or len(title) < 28:
        return False
    clean_path = re.sub(r"^https?://[^/]+/?", "", href).strip("/")
    # Écarter les pages d'accueil de rubriques (ex: /securite/ ou /actualites/ sans slug d'article)
    if not clean_path or clean_path.startswith("forums/"):
        return False
    segments = [s for s in clean_path.split("/") if s]
    if len(segments) == 1 and len(segments[0]) < 20:
        return False
    return True


def fetch_html_clip(horizon, url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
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
                raw_entries.append((unescape(m_link.group(1)).strip(), clean_tags(m_link.group(2)), clean_tags(m_desc.group(1)) if m_desc else ""))
    else:
        for raw_href, raw_title in re.findall(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', html, re.S)[:25]:
            raw_entries.append((unescape(raw_href).strip(), clean_tags(raw_title), ""))

    for href, title, desc in raw_entries:
        if not is_valid_article(href, title):
            continue
        lang, origin = detect_lang_and_origin(title, href, horizon)
        summary = fetch_article_summary(href, desc)
        items.append({
            "horizon": horizon,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "source": f"Inoreader • Flux {horizon}",
            "langue": lang,
            "origine": origin,
            "titre": title,
            "url": href,
            "statut": "en_attente",
            "resume": summary,
            "justification": build_accepted_justification(horizon, title, lang),
        })
    return items


def main():
    data = load_existing()
    if "articles" not in data or not isinstance(data["articles"], list):
        data["articles"] = []

    # Enrichir aussi les articles déjà en attente qui avaient l'ancienne phrase générique
    updated_pending = []
    for art in data["articles"]:
        if art.get("statut") == "en_attente" and "Nouvel article remonté" in art.get("resume", ""):
            art["resume"] = fetch_article_summary(art.get("url", ""), "")
            updated_pending.append(art)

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

    to_send = newly_added if newly_added else updated_pending
    if to_send:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        send_gmail_digest(to_send[:12])
    else:
        print("Aucune nouvelle source à résumer.")


if __name__ == "__main__":
    main()
