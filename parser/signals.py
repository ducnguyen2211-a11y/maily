"""Zusatzsignale aus Mails: Abmelde-Header, Tracking, Einwilligungsspur, Absender-Echtheit.
Alles Heuristiken, nichts davon ist ein Beleg. Fehlt ein Signal, kommt None/False, nie geraten."""
import re
from urllib.parse import urlparse

# --- Abmelde-Header (RFC 2369 / RFC 8058) ---
def unsub_header(headers):
    lu = (headers.get("List-Unsubscribe") or "").strip()
    post = (headers.get("List-Unsubscribe-Post") or "").lower()
    urls = re.findall(r"<(https?://[^>]+)>", lu)
    mailto = re.findall(r"<(mailto:[^>]+)>", lu)
    return {
        "present": bool(lu),
        "one_click": "list-unsubscribe=one-click" in post and bool(urls),  # RFC 8058: POST an die URL genügt
        "http": urls[0] if urls else None,
        "mailto": mailto[0] if mailto else None,
    }

# --- Tracking ---
TRACK_HOST = re.compile(r"(^|\.)(click|clicks|track|trk|trck|links?|email|e|go|ct|r|mandrillapp|sendgrid|list-manage|"
                        r"mailchimp|klclick\d*|klaviyo|hubspot\w*|sailthru|mcsv|exacttarget|sfmc|cheetahmail|rs6|"
                        r"emltrk|ngrok|customeriomail|braze|bnc|iterable|marketo|mkto)\.", re.I)
TRACK_PARAM = re.compile(r"[?&](utm_|mc_eid|_hsenc|mkt_tok|sc_|ref=)")

# Zählaufrufe erkennt man oft nur an der Adresse, nicht an der Größe (z. B. .../g/collect?...uid=...)
PIXEL_URL = re.compile(r"google-analytics\.com|/(g/)?collect\b|/(wf/)?open(\.gif|\.png|\b)|/pixel\b|/beacon\b|/track(ing)?/open|/imp(ression)?\b", re.I)

def is_pixel_url(src):
    return bool(PIXEL_URL.search(src or ""))

def _int(v):
    m = re.match(r"\s*(\d+)", str(v or ""))
    return int(m.group(1)) if m else None

def tracking(soup, sender_domain=""):
    pixels = 0
    for img in soup.find_all("img"):
        w, h = _int(img.get("width")), _int(img.get("height"))
        st = (img.get("style") or "").replace(" ", "").lower()
        if (w is not None and w <= 1) or (h is not None and h <= 1) or "width:1px" in st or "height:1px" in st \
                or is_pixel_url(img.get("src")):
            pixels += 1
    links = [a.get("href") for a in soup.find_all("a") if (a.get("href") or "").startswith("http")]
    tracked = 0
    for u in links:
        host = urlparse(u).hostname or ""
        if sender_domain and host.endswith(sender_domain) and not TRACK_HOST.search(host):
            continue
        if TRACK_HOST.search(host) or TRACK_PARAM.search(u):
            tracked += 1
    return {"pixels": pixels, "links": len(links), "tracked_links": tracked, "pixel_present": pixels > 0}

# --- Einwilligungsspur ---
S = r"(?:[^.]|\.(?=\S))"   # ein Punkt direkt vor Nicht-Leerzeichen (Datum, Domain) beendet den Satz nicht
END = r"\.(?=\s|$)"
FOOTER_PATTERNS = [
    rf"(du|sie) erh[aä]lt(st|en)? (diese|diesen)\s*(e-?mail|newsletter|nachricht|mails?)[^.]{{0,40}}(weil|da)\s{S}{{3,200}}?{END}",
    rf"(weil|da) (du|sie) sich?\s{S}{{0,80}}(angemeldet|registriert|abonniert|eingetragen){S}{{0,120}}?{END}",
    rf"you(?:'|\u2019)?(?:re| are) receiving this (?:e-?mail|message|newsletter)?\s*because\s{S}{{3,200}}?{END}",
    rf"you (?:are )?receiv(?:e|ing) this (?:e-?mail|message|newsletter) (?:because|as)\s{S}{{3,200}}?{END}",
    rf"you (?:signed|opted|subscribed)\s?(?:up|in)?\s{S}{{3,160}}?{END}",
    rf"vous recevez (?:cet|ce|cette) (?:e-?mail|courriel|message|newsletter)[^.]{{0,40}}(?:car|parce que)\s{S}{{3,200}}?{END}",
]
FOOTER_RE = [re.compile(p, re.I) for p in FOOTER_PATTERNS]

def footer_sentence(text):
    t = re.sub(r"\s+", " ", text or "")
    for r in FOOTER_RE:
        m = r.search(t)
        if m:
            return m.group(0).strip()[:260]
    return None

DOI_SUBJ = re.compile(r"(best[aä]tig\w*|confirm\w*|verify|verifizier\w*|activate|aktivier\w*)[^.]{0,40}(anmeldung|abo\b|abonnement|subscription|e-?mail(-adresse)?|newsletter|address|adresse|registrierung)|"
                      r"(anmeldung|subscription|abonnement|newsletter|registrierung)[^.]{0,30}(best[aä]tig\w*|confirm\w*)|"
                      r"one more step|noch ein schritt|last step|almost (done|there)|fast geschafft|bitte best[aä]tigen|please confirm|confirm your", re.I)
WELCOME_SUBJ = re.compile(r"\b(willkommen|welcome|bienvenue|danke f[uü]r deine anmeldung|thanks? for (signing up|subscribing)|you'?re (in|subscribed|on the list)|du bist dabei)\b", re.I)

def consent_trace(subject, text):
    """kind: 'doi' (Bestätigungsanfrage) | 'welcome' | None. Nur aus dem Betreff, der Text wird nur zur Bestätigung gelesen."""
    s = subject or ""
    if DOI_SUBJ.search(s):
        return "doi"
    if WELCOME_SUBJ.search(s):
        return "welcome"
    return None

# --- Absender-Echtheit (aus dem Authentication-Results-Header des empfangenden Servers) ---
def auth_results(headers):
    """Nur Googles eigenes Prüfergebnis zählt (authserv-id mx.google.com): weitere Authentication-Results-Header
    kann der Absender selbst mitschicken (RFC 8601 §5). DKIM zählt nur, wenn die signierende Domain zur From-Domain passt."""
    ar = str(headers.get("Authentication-Results") or "").lower()
    if not ar.strip().startswith("mx.google.com"):
        ar = ""
    out = {}
    for k in ("spf", "dmarc"):
        m = re.search(rf"\b{k}=(\w+)", ar)
        out[k] = m.group(1) if m else None
    frm = (re.search(r"@([\w.-]+)", str(headers.get("From") or "")) or [None, ""])[1].lower()
    aligned = lambda d: bool(frm) and (frm == d or frm.endswith("." + d) or d.endswith("." + frm))
    dk = [(r, d) for r, d in re.findall(r"\bdkim=(\w+)[^;]*?header\.[id]=@?([\w.-]+)", ar)]
    out["dkim"] = ("pass" if any(r == "pass" and aligned(d) for r, d in dk)
                   else "fremd" if any(r == "pass" for r, _ in dk)     # gültig signiert, aber von anderer Domain
                   else dk[0][0] if dk else None)
    out["all_pass"] = all(out[k] == "pass" for k in ("spf", "dkim", "dmarc"))
    return out
