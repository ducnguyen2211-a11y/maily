"""Regel-Parser: E-Mail (HTML + Klartext) -> Feed-Karte. Keine KI, kein Netzwerk.

Benutzung:
    from cardparser import parse_eml
    card = parse_eml("mail.eml")

Alle Regeln sind Heuristiken, an wenigen Mails entwickelt. Messen mit measure.py.
"""
import re
import html
import email
from email import policy
from collections import Counter
from bs4 import BeautifulSoup
import signals

INVISIBLE = re.compile(r"[​-‏͏﻿⁠\xa0­]")

UNSUB_RE = re.compile(r"unsubscribe|abmelden|abbestellen|austragen|d[ée]sinscri|opt[- ]?out|preferences", re.I)
PROMO_RE = re.compile(r"\b(sale|rabatt\w*|discount|angebot\w*|offer|deal|gutschein\w*|coupon|promo|black friday|cyber monday|"
                      r"gratis|free trial|win\b|gewinn\w*|sichere dir|sichern|save \d|% off|off your|bonus|limited time|nur noch|last (chance|call)|"
                      r"jetzt kaufen|shop now|claim)\b", re.I)
TXN_RE = re.compile(r"\b(order|bestell\w*|receipt|beleg|rechnung\w*|invoice|booking|buchung\w*|reservation|reservierung\w*|"
                    r"itinerary|boarding|shipped|versand\w*|versendet|delivery|lieferung\w*|zahlung\w*|payment|passwort|password|"
                    r"verification|verify|best[aä]tig\w*|your code|security code|sign[- ]?in|login|anmeld\w*|"
                    r"commande|facture|livraison|exp[ée]di\w*|paiement)\b", re.I)
NOTIF_RE = re.compile(r"\b(invited|commented|mentioned|replied|new message|neue nachricht|followers?|follow(ed|s) you|"
                      r"cited|snapshot of your|your week|weekly summary|new (login|device)|notification|benachrichtigung|"
                      r"profile views|connection request|complete your profile)\b", re.I)
# Pflicht-Hinweise (AGB, Datenschutz, Preise, Steuern): gleicher Inhalt für alle -> INFORMATION, auch mit Prozentzahl
NOTICE_RE = re.compile(r"\b(terms( of (service|use))?|\w*bedingungen|agb|datenschutz\w*|privacy|confidentialit[ée]|"
                       r"conditions g[ée]n[ée]rales|(price|pricing|preis|tax|steuer)\w*\s+(updates?|changes?|[äa]nderung\w*|anpassung\w*)|"
                       r"preis[äa]nderung\w*|preisanpassung\w*|important updates?|wichtige (änderung|hinweis|information)\w*|"
                       r"(changes|updates?) to (our|your)|änderungen? (an|unserer|der))\b", re.I)
PLATFORMS = ("linkedin", "facebook", "instagram", "twitter", "x.com", "github", "bandcamp", "researchgate", "slack", "discord")

OFFER_RE = re.compile(r"(?<![\d.,])([1-9]\d?)\s?%(?:\s*(?:off|rabatt|discount|sparen|reduction))?|(?:save|spare|sparen)\s+(?:€|\$|£)?\s?\d+|(?:€|\$|£)\s?\d+\s*(?:off|rabatt)", re.I)
MONTH = (r"(?:jan(?:uar|uary|vier)?|feb(?:ruar|ruary)?|f[ée]v(?:rier)?|m[äa]rz|march|mars|apr(?:il)?|avr(?:il)?|ma[iy]|jun[ie]?|juin|"
         r"jul[iy]?|juil(?:let)?|aug(?:ust)?|ao[uû]t|sep(?:t(?:ember|embre)?)?|o[ck]t(?:ober|obre)?|nov(?:ember|embre)?|de[cz](?:ember)?|d[ée]c(?:embre)?)")
EXPIRY_RE = re.compile(r"(?:until|bis|ends?|endet|valid (?:until|through)|expires?|jusqu['’]au|g[üu]ltig bis)\s+(?:zum\s+|zur\s+|to\s+|on\s+|au\s+)?"
                       r"((?:mon|tue|wed|thu|fri|sat|sun|mo|di|mi|do|fr|sa|so)[a-z]*,?\s+)?"
                       rf"(\d{{1,2}}[./]\s?\d{{1,2}}\.?(?:\s?\d{{2,4}})?|\d{{1,2}}\.?\s+{MONTH}\.?(?:\s?\d{{4}})?|{MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s*\d{{4}})?)\b", re.I)
TTL_RE = re.compile(r"(?:expires?|expire|läuft|gültig|valid|valable)\D{0,25}?(\d{1,3})\s*(?:min|minutes|minuten)\b", re.I)
CODE_KEYWORDS = re.compile(r"verification|verify|best[aä]tigungs?code|pr[üu]f(ungs)?code|zugangscode|anmeldecode|einmalcode|sicherheitscode|security code|one[- ]?time|einmal|otp|\bcode\b|\bpin\b|log[- ]?in|sign[- ]?in", re.I)
CODE_TOKEN = re.compile(r"(?<![\w€$.,*-])(\d{4,8}|[A-Z0-9]{3}-[A-Z0-9]{3}|[A-Z0-9]{6,8})(?!\w)(?![.,-]\w)")
ADDRESS_RE = re.compile(r"\b\d{5}\b|stra(ß|ss)e\b|\bstr\.|\bstreet\b|\brue\b", re.I)
# Zusätze, die nicht zur Marke gehören: Abteilung, Land, Stadt ("Studio Puls - Berlin")
BRAND_NOISE = re.compile(r"(\s+(notification system|notifications?|client services|customer (care|service)|support|"
                         r"france|fr|de|deutschland|germany|uk|es|it)|\s+-\s+\w+)+$", re.I)
GENERIC_LOCAL = re.compile(r"^(no-?reply|noreply|donotreply|do-not-reply|info|news(letter)?|hello|team|mail|service|support|contact)$", re.I)
DISCOUNT_CONTEXT = re.compile(r"rabatt|discount|promo|coupon|gutschein|% ?off|sale|angebot", re.I)
SOCIAL_RE = re.compile(r"facebook|twitter|instagram|linkedin|youtube|tiktok|pinterest|icon|social|badge|appstore|app-store|google-play|googleplay", re.I)
BUTTON_SKIP = re.compile(r"unsubscribe|refuser|ablehnen|decline|opt[- ]?out|abmelden|abbestellen|view (in|it in your) browser|im browser|privacy|datenschutz|impressum|preferences|einstellungen|manage", re.I)


def clean(s):
    return re.sub(r"\s+", " ", INVISIBLE.sub(" ", s or "")).strip()


def _style(tag):
    return (tag.get("style") or "").replace(" ", "").lower()


def _width(img):
    """int (px), 'fluid' (100 %) oder None (unbekannt)."""
    w = (img.get("width") or "").strip().lower()
    m = re.match(r"^(\d+)(px)?$", w)
    if m:
        return int(m.group(1))
    if w.endswith("%"):
        return "fluid"
    st = _style(img)
    m = re.search(r"(?<![-\w])width:(\d+)px", st)
    if m:
        return int(m.group(1))
    if re.search(r"(?:max-)?width:100%", st):
        return "fluid"
    return None


def _height(img):
    h = (img.get("height") or "").strip().lower()
    m = re.match(r"^(\d+)(px)?$", h)
    if m:
        return int(m.group(1))
    m = re.search(r"height:(\d+)px", _style(img))
    return int(m.group(1)) if m else None


def _hidden(tag):
    for t in [tag] + list(tag.parents):
        st = _style(t) if hasattr(t, "get") else ""
        if "display:none" in st or ("max-height:0" in st and "overflow:hidden" in st) or "visibility:hidden" in st:
            return True
    return False


def extract_preheader(soup):
    for i, el in enumerate(soup.find_all(["div", "span", "p", "td"])):
        if i > 12:
            break
        st = _style(el)
        if "display:none" in st or ("max-height:0" in st and "overflow:hidden" in st) or "mso-hide:all" in st:
            txt = clean(el.get_text(" "))
            if len(txt) >= 8:
                return txt
    return None


def extract_teaser(preheader, text):
    if preheader:
        return html.unescape(preheader)[:200]
    t = re.sub(r"</?[a-zA-Z][^>]{0,200}>", " ", html.unescape(text or ""))   # nach dem Entschlüsseln können Tags auftauchen
    t = re.sub(r"\(?\s*https?://\S+\s*\)?", " ", t)   # manche Klartext-Teile enthalten &auml;
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = UNSUB_RE.sub(" ", t)                     # "Abmelden"-Linktext gehört nicht in den Teaser
    lines = [clean(l) for l in t.splitlines()]
    lines = [l for l in lines if len(l) > 25 and not re.match(r"^(hi|hallo|hello|dear|liebe[r]?)\b", l, re.I)]
    return " ".join(lines[:2])[:200] or None


def has_unsub_link(soup, text):
    for a in soup.find_all("a"):
        if UNSUB_RE.search(clean(a.get_text(" "))) or UNSUB_RE.search(a.get("href") or ""):
            return True
    return bool(UNSUB_RE.search(text or ""))


def extract_hero(soup, brand):
    order = {id(t): i for i, t in enumerate(soup.find_all(True))}
    last_unsub = -1
    for a in soup.find_all("a"):
        if UNSUB_RE.search(clean(a.get_text(" "))) or "unsubscribe" in (a.get("href") or "").lower():
            last_unsub = max(last_unsub, order.get(id(a), -1))
    brand_tokens = [t for t in re.split(r"\W+", (brand or "").lower()) if len(t) > 3]
    for img in soup.find_all("img"):
        src = img.get("src") or ""
        alt = (img.get("alt") or "")
        w, h = _width(img), _height(img)
        if not src or src.startswith("cid:") and False:
            continue
        if (isinstance(w, int) and w <= 3) or (h is not None and h <= 3):
            continue                                   # Tracking-Pixel
        if signals.is_pixel_url(src):
            continue                                   # Zählaufruf, an der Adresse erkannt
        if _hidden(img):
            continue
        if SOCIAL_RE.search(src) or SOCIAL_RE.search(alt) or SOCIAL_RE.search(" ".join(img.get("class") or [])):
            continue
        if "logo" in (alt + src + " ".join(img.get("class") or [])).lower():
            continue
        if any(t in alt.lower() for t in brand_tokens) and (w is None or (isinstance(w, int) and w <= 250)):
            continue                                   # Marken-Logo
        if last_unsub >= 0 and order.get(id(img), 0) > last_unsub:
            continue                                   # Footer
        if h is not None and h < 60:
            continue
        if isinstance(w, int) and h and w / h > 3.5:
            continue                                   # flacher Streifen = Logo-/Kopfleiste
        if isinstance(w, int):
            if w >= 300:
                return {"src": src, "conf": "high", "width": w}
            continue
        # Breite unbekannt oder 100 %
        return {"src": src, "conf": "mid", "width": w}
    return None


# Kein Aufruf zum Handeln: Adressen, maskierte Konto-/Kartennummern, Konto-Navigation, Allerweltswörter
CTA_SKIP = re.compile(r"@|[•*·]{3,}|\b(mein|my|dein|your)\s+(konto|account|profil|profile)\b|"
                      r"^(support|hilfe|help|kontakt|contact|hier|here|ici|mehr|plus|more|faq|login|anmelden|"
                      r"instagram|facebook|linkedin|twitter|x|youtube|tiktok|pinterest|whatsapp|threads|reddit|discord|telegram|spotify|snapchat|mastodon|bluesky)$|"
                      r"d[ée]sinscri|^(?=.*\d)(?-i:[0-9A-Z]+(?:-[0-9A-Z]+)+)$", re.I)   # Referenz wie A1B2C3-D4E5F6


def extract_cta(soup, recipient=None):
    """Erster Button (Link mit Hintergrundfarbe und Button-Form) im oberen Dreiviertel der Mail;
    einer aus dem Fußbereich nur, wenn oben keiner ist (dort stehen Pflichtangaben, Konto-Links)."""
    tags = soup.find_all(True)
    pos = {id(t): k for k, t in enumerate(tags)}
    footer = None
    for a in soup.find_all("a"):
        txt = clean(a.get_text(" "))
        if not (2 <= len(txt) <= 45) or BUTTON_SKIP.search(txt) or ADDRESS_RE.search(txt) or CTA_SKIP.search(txt) \
                or BUTTON_SKIP.search(a.get("href") or "") or (recipient and recipient.lower() in txt.lower()):
            continue
        if a.find("img"):
            continue
        for hld in [a] + list(a.parents)[:3]:
            st = _style(hld)
            has_bg = re.search(r"background(?:-color)?:(?!none|transparent|#fff\b|#ffffff|white)", st) or hld.get("bgcolor")
            has_shape = "border-radius" in st or "padding" in st or "display:inline-block" in st
            if has_bg and (has_shape or hld.name in ("td", "a")):
                m = re.search(r"background(?:-color)?:(#[0-9a-f]{3,6})", st)
                cta = {"text": txt, "color": m.group(1) if m else hld.get("bgcolor"), "href": a.get("href")}
                if pos[id(a)] < 0.75 * len(tags):
                    return cta
                footer = footer or cta
                break
    return footer


def _sat(hexcol):
    h = hexcol.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None
    mx, mn = max(r, g, b), min(r, g, b)
    return (mx - mn) / 255 if mx else 0


def extract_accent(soup, cta):
    if cta and cta.get("color") and (_sat(cta["color"]) or 0) > 0.25:
        return cta["color"]
    cnt = Counter()
    for tag in soup.find_all(True):
        for m in re.finditer(r"#[0-9a-fA-F]{6}\b", (tag.get("style") or "") + " " + (tag.get("bgcolor") or "")):
            s = _sat(m.group(0))
            if s is not None and s > 0.4:
                cnt[m.group(0).lower()] += 1
    return cnt.most_common(1)[0][0] if cnt else None


def extract_offer(subject, teaser, text):
    for src in (subject, teaser, (text or "")[:2500]):
        if not src:
            continue
        for m in OFFER_RE.finditer(src):
            if re.search(r"(vat|mwst|ust|tva|tax|steuer|zins\w*|interest)\W{0,4}$", src[max(0, m.start() - 15):m.start()], re.I):
                continue                     # Steuersatz/Zinssatz ist kein Rabatt
            return clean(m.group(0))
    return None


def extract_expiry(text, subject=""):
    m = EXPIRY_RE.search(clean(text or "")[:4000]) or EXPIRY_RE.search(subject or "")
    return clean(m.group(0)) if m else None


def detect_code(subject, text):
    body = clean((subject or "") + " . " + (text or "")[:3000])
    for kw in CODE_KEYWORDS.finditer(body):
        window = body[max(0, kw.start() - 60): kw.end() + 80]
        if DISCOUNT_CONTEXT.search(window):
            continue
        for tok in CODE_TOKEN.finditer(window):
            val = tok.group(1)
            if val.isalpha() or re.fullmatch(r"(19|20)\d{2}", val):
                continue
            if re.fullmatch(r"\d{5}", val) and re.match(r"\s+[A-ZÄÖÜ][a-zäöüéè]", window[tok.end():]):
                continue                     # Postleitzahl vor Ortsname, kein Code
            return val
    return None


def classify(sender, subject, text, preheader, offer, expiry, code, unsub, hero, bulk_header=False):
    s = {"WERBUNG": 0.0, "INFORMATION": 0.0, "TRANSAKTION": 0.0}   # Plattform-Hinweise zählen als INFORMATION (Entscheidung 05.12.2026)
    sig = {k: 0 for k in s}
    subj, body = (subject or ""), clean((preheader or "") + " " + (text or "")[:3000])
    dom = (sender or "").lower()

    if NOTICE_RE.search(subj):
        s["INFORMATION"] += 3; sig["INFORMATION"] += 1
    # Angebot oben (Betreff/Vorschau) = Ziel der Mail; nur im Text = Banner in einem Newsletter
    offer_top = bool(offer) and (offer in subj or offer in (preheader or ""))
    if offer_top:
        s["WERBUNG"] += 2; sig["WERBUNG"] += 1
    elif offer:
        s["WERBUNG"] += 1
    if expiry:
        s["WERBUNG"] += 1; sig["WERBUNG"] += 1
    if PROMO_RE.search(subj):
        s["WERBUNG"] += 2; sig["WERBUNG"] += 1
    elif PROMO_RE.search(body):
        s["WERBUNG"] += 1

    if code:
        s["TRANSAKTION"] += 3; sig["TRANSAKTION"] += 1
    if TXN_RE.search(subj):
        s["TRANSAKTION"] += 3; sig["TRANSAKTION"] += 1
    elif TXN_RE.search(body):
        s["TRANSAKTION"] += 1
    if not unsub:
        s["TRANSAKTION"] += 1; sig["TRANSAKTION"] += 1
    if bulk_header and not code:          # List-Unsubscribe = Massenversand
        s["TRANSAKTION"] -= 2

    # Plattform-Hinweis: ohne Abmelde-Link persönlich (TRANSAKTION), mit Abmelde-Link Massenversand (INFORMATION)
    notif_to = "INFORMATION" if unsub else "TRANSAKTION"
    if NOTIF_RE.search(subj) or NOTIF_RE.search(body):
        s[notif_to] += 2; sig[notif_to] += 1
    if any(p in dom for p in PLATFORMS):
        s[notif_to] += 1; sig[notif_to] += 1

    if unsub and not offer_top and not PROMO_RE.search(subj):
        s["INFORMATION"] += 2; sig["INFORMATION"] += 1
    if len(text or "") > 800:
        s["INFORMATION"] += 1
    if hero:
        s["INFORMATION"] += 0.5

    ranked = sorted(s.items(), key=lambda kv: kv[1], reverse=True)
    (top, v1), (_, v2) = ranked[0], ranked[1]
    if v1 >= 3 and v1 - v2 >= 2 and sig[top] >= 2:
        conf = "high"
    elif v1 - v2 >= 1 and v1 >= 2:
        conf = "mid"
    else:
        conf = "low"
    return top, conf, s


def brand_name(display_name, sender):
    """'Sean from Lumen' -> 'Lumen'; 'Nina (Pingwatch)' -> 'Pingwatch'; ohne Anzeigename -> Domainname."""
    if display_name and "@" not in display_name:
        n = display_name.strip()
        m = re.match(r".+?\s+(?:from|von|de chez)\s+(.+)$", n)
        n = m.group(1) if m else n
        n = BRAND_NOISE.sub("", n).strip()
        m = re.match(r".+?\s*\(([^)]+)\)$", n)       # Person/Langname (Marke) -> Marke
        return m.group(1).strip() if m else n
    local, _, dom = (sender or "").partition("@")
    if GENERIC_LOCAL.match(local) and dom:
        parts = dom.split(".")
        return parts[-2].capitalize() if len(parts) >= 2 else dom
    return local or None


def parse(html, text, subject, sender, display_name=None, headers=None):
    headers = headers or {}
    soup = BeautifulSoup(html or "", "lxml")
    if not text and html:
        text = clean(soup.get_text(" "))
    brand = brand_name(display_name, sender)
    preheader = extract_preheader(soup)
    unsub = has_unsub_link(soup, text)
    hero = extract_hero(soup, brand)
    cta = extract_cta(soup, email.utils.parseaddr(headers.get("To") or "")[0] or None)
    notice = NOTICE_RE.search(subject or "")
    offer = None if notice else extract_offer(subject, preheader, text)      # 14 % Steuer ist kein Rabatt
    expiry = None if notice else extract_expiry(text, subject)
    code = detect_code(subject, text)
    uh = signals.unsub_header(headers)
    typ, conf, scores = classify(sender, subject, text, preheader, offer, expiry, code, unsub, hero, uh["present"])
    ttl = TTL_RE.search(clean(text or "")[:3000]) if code else None
    return {
        "brand": brand, "title": subject, "teaser": extract_teaser(preheader, text),
        "preheader": bool(preheader), "hero": hero, "cta": cta, "accent": extract_accent(soup, cta),
        "offer": offer, "expiry": expiry, "code": bool(code), "code_value": code,
        "code_ttl_min": int(ttl.group(1)) if ttl else None, "unsub": unsub,
        "type": typ, "conf": conf, "scores": scores,
        "signals": {
            "unsub_header": uh,
            "tracking": signals.tracking(soup, (sender or "").split("@")[-1]),
            "footer_sentence": signals.footer_sentence(text),
            "consent_trace": signals.consent_trace(subject, text),
            "auth": signals.auth_results(headers),
        },
    }


def parse_eml(path):
    with open(path, "rb") as f:
        msg = email.message_from_binary_file(f, policy=policy.default)
    html_part = msg.get_body(preferencelist=("html",))
    text_part = msg.get_body(preferencelist=("plain",))
    html = html_part.get_content() if html_part else ""
    text = text_part.get_content() if text_part else ""
    frm = msg.get("From", "")
    name, addr = email.utils.parseaddr(frm)
    return parse(html, text, msg.get("Subject", ""), addr, display_name=name or None, headers=dict(msg.items()))
