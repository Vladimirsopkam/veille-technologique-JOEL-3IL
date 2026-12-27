import os, json, smtplib, feedparser
from email.mime.text import MIMEText
from datetime import datetime

# Flux RSS officiels correspondant exactement aux 3 horizons de Joel Mvaldini Sopkam
FEEDS = {
    "H1": ["https://www.cert.ssi.gouv.fr/alerte/feed/", "https://status.openai.com/history.rss"],
    "H2": ["https://www.lemagit.fr/rss/ContentSyndication.xml", "https://packetpushers.net/feed/"],
    "H3": ["https://cyber.gouv.fr/actualites/feed", "https://www.berec.europa.eu/en/rss.xml"]
}

KEYWORDS = {
    "H1": ["ia", "ai", "llm", "prompt", "agent", "openai", "copilot", "microsoft", "faille"],
    "H2": ["réseau", "network", "ansible", "zabbix", "snmp", "netops", "automatisation"],
    "H3": ["nis 2", "nis2", "recyf", "anssi", "résilience", "berec", "infrastructure"]
}

def main():
    with open("data.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    known_urls = {a["url"] for a in data["articles"]}
    new_hits = []

    for horizon, urls in FEEDS.items():
        for url in urls:
            feed = feedparser.parse(url)
            for entry in feed.entries[:5]:
                link = entry.get("link", "")
                title = entry.get("title", "")
                if link and link not in known_urls:
                    if any(k in title.lower() for k in KEYWORDS[horizon]):
                        new_hits.append((horizon, title, link))

    if new_hits and os.getenv("GMAIL_USER") and os.getenv("GMAIL_APP_PASSWORD"):
        repo = os.getenv("GITHUB_REPOSITORY", "ton-pseudo/ma-veille")
        for horizon, title, link in new_hits[:3]:
            vote_yes = f"https://github.com/{repo}/issues/new?title=VOTE_OUI|{horizon}|{title[:60]}&body=URL:{link}"
            html_mail = f'''
            <div style="font-family:sans-serif;max-width:560px;padding:16px;border:1px solid #e2e8f0;border-radius:10px;">
              <p style="color:#2563eb;font-weight:bold;">Sujet {horizon} — Nouvelle trouvaille de veille</p>
              <h3>{title}</h3>
              <p><strong>Source :</strong> <a href="{link}">{link}</a></p>
              <p>Est-ce pertinent pour l'ajouter à ton site de veille ?</p>
              <a href="{vote_yes}" style="display:inline-block;background:#16a34a;color:#fff;padding:10px 16px;border-radius:6px;text-decoration:none;font-weight:bold;">✅ Pertinent (Ajouter au site)</a>
            </div>
            '''
            msg = MIMEText(html_mail, "html", "utf-8")
            msg["Subject"] = f"[Veille {horizon}] Sujet trouvé : {title[:55]}"
            msg["From"] = os.getenv("GMAIL_USER")
            msg["To"] = os.getenv("GMAIL_USER")
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(os.getenv("GMAIL_USER"), os.getenv("GMAIL_APP_PASSWORD"))
                server.send_message(msg)

if __name__ == "__main__":
    main()
