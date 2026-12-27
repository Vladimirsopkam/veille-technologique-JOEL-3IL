import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime
from html import unescape

INOREADER_HTML_CLIPS = {
    "H1": "https://www.inoreader.com/stream/user/1003657698/tag/H1%20%E2%80%93%20S%C3%A9curit%C3%A9%20de%20l%E2%80%99IA/view/html?cs=m",
    "H2": "https://www.inoreader.com/stream/user/1003657698/tag/H2%20%E2%80%93%20Administration%20r%C3%A9seau/view/html?cs=m",
    "H3": "https://www.inoreader.com/stream/user/1003657698/tag/H3%20-%20Securite%20infra/view/html?cs=m",
}

DATA_FILE = "data.json"
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "").strip()
USER_EMAIL = "vladimirjoel002@gmail.com"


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


def build_kpi_justification(horizon, title, lang):
    t = title.lower()
    lang_note = "Source francophone prioritaire." if lang == "FR" else "Source internationale de référence (traduisible en FR sur le site)."
    if horizon == "H1":
        if any(w in t for w in ["prompt", "injection", "agent", "rag", "owasp", "llm"]):
            return f"Retenue (H1 • KPI K1 Pertinence & K5 Utilité) : Explique comment bloquer les manipulations et fuites de données sur les assistants d'IA en entreprise. {lang_note}"
        return f"Retenue (H1 • KPI K1 Pertinence & K3 Autorité) : Aide à sécuriser le déploiement des outils d'IA et à anticiper leurs failles techniques. {lang_note}"
    if horizon == "H2":
        if any(w in t for w in ["ansible", "netops", "automat", "zabbix", "supervis"]):
            return f"Retenue (H2 • KPI K1 Pertinence & K5 Utilité) : Montre comment automatiser et superviser le réseau pour éviter les erreurs manuelles de configuration. {lang_note}"
        return f"Retenue (H2 • KPI K3 Autorité & K4 Fraîcheur) : Alerte technique utile au quotidien d'un administrateur réseau pour maintenir les équipements à jour. {lang_note}"
    return f"Retenue (H3 • KPI K1 Pertinence & K3 Autorité) : Éclaire les exigences de protection des infrastructures critiques et la conformité européenne (NIS 2). {lang_note}"


def send_brevo_digest(new_articles):
    if not BREVO_API_KEY:
        print("ERREUR : BREVO_API_KEY est vide dans GitHub Secrets.")
        return
    if not new_articles:
        print("Aucun article à envoyer.")
        return

    rows_html = ""
    for art in new_articles:
        horizon = art.get("horizon", "H1")
        langue = art.get("langue", "FR")
        origine = art.get("origine", "France")
        date = art.get("date", "2026-12-27")
        titre = art.get("titre", "Article de veille")
        resume = art.get("resume") or art.get("resume_simple") or "Résumé disponible sur le site."
        justif = art.get("justification") or art.get("pourquoi_choisi") or "Source validée pour le suivi Bachelor 3 ASRC."
        url = art.get("url", "https://vladimirsopkam.github.io/veille-technologique-JOEL-3IL/")

        rows_html += f"""
        <div style="border-left:4px solid #172033;padding:12px 16px;margin-bottom:16px;background:#f6f8fa;">
          <div style="font-size:12px;color:#586174;font-weight:bold;">{horizon} • {langue} ({origine}) • {date}</div>
          <h3 style="margin:6px 0;font-size:16px;color:#172033;">{titre}</h3>
          <p style="margin:6px 0;font-size:14px;color:#333;">{resume}</p>
          <p style="margin:6px 0;font-size:13px;color:#1d7a3e;"><strong>Analyse KPI :</strong> {justif}</p>
          <div style="margin-top:10px;">
            <a href="{url}" style="background:#1d7a3e;color:#fff;padding:8px 14px;text-decoration:none;border-radius:5px;font-size:13px;font-weight:bold;margin-right:8px;">✓ Lire & Valider dans la veille</a>
            <a href="https://vladimirsopkam.github.io/veille-technologique-JOEL-3IL/#sources" style="background:#dc2626;color:#fff;padding:8px 14px;text-decoration:none;border-radius:5px;font-size:13px;font-weight:bold;">Gérer / Décliner sur le site</a>
          </div>
        </div>
        """

    payload = {
        "sender": {"name": "veille technologique", "email": USER_EMAIL},
        "to": [{"email": USER_EMAIL, "name": "Joel Mvaldini Sopkam"}],
        "subject": f"[Veille 3iL] {len(new_articles)} source(s) à valider (H1/H2/H3)",
        "htmlContent": f"""
        <html><body style="font-family:Segoe UI,sans-serif;color:#172033;max-width:650px;margin:auto;">
          <h2>Nouveaux articles collectés via Inoreader</h2>
          <p>Bonjour Joel, voici le résumé des sources détectées. Lis le résumé ci-dessous et clique pour valider ou gérer sur ton site :</p>
          {rows_html}
        </body></html>
        """,
    }

    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "accept": "application/json",
            "api-key": BREVO_API_KEY,
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(f"SUCCES BREVO : E-mail envoyé à {USER_EMAIL} (statut {resp.status}).")
    except urllib.error.HTTPError as exc:
        print(f"ERREUR HTTP BREVO {exc.code} : {exc.read().decode('utf-8', errors='ignore')}")
    except Exception as exc:
        print(f"ERREUR BREVO : {exc}")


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
            "justification": build_kpi_justification(horizon, title, lang),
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
        send_brevo_digest(newly_added)
    else:
        print("Aucune nouvelle source — envoi d'un test Brevo avec le dernier article.")
        if data["articles"]:
            send_brevo_digest([data["articles"][0]])


if __name__ == "__main__":
    main()
