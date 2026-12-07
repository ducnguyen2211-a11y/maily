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
TXN_RE = re.compile(r"\b(order|bestell\w*|receipt|beleg|(ab|beitrags|kunden|monats|jahres|strom|gas|teil|schluss)?rechnung(en|sbetrag|snummer)?|"
                    r"invoice|accus[ée] de r[ée]ception|eingangsbest[äa]tigung|justificatif|mot de passe|virement|relev[ée] de compte|"
                    r"booking|buchung\w*|reservation|reservierung\w*|"
                    r"itinerary|boarding|shipped|versand\w*|versendet|delivery|lieferung\w*|zahlung\w*|payment|passwort|password|"
                    r"verification|verify|best[aä]tig\w*|your code|security code|sign[- ]?in|login|anmeld\w*|"
                    r"commande|facture|livraison|exp[ée]di\w*|paiement)\b", re.I)
NOTIF_RE = re.compile(r"\b(invited|commented|mentioned|replied|kommentiert|erw[äa]hnt|geantwortet|a comment[ée]|"
                      r"new message|neue nachricht|followers?|follow(ed|s) you|your (1st |first )?contribution|"
                      r"cited|snapshot of your|new (login|device)|notification|benachrichtigung|"
                      r"profile views|connection request)\b", re.I)
# Pflicht-Hinweise (AGB, Datenschutz, Preise, Steuern): gleicher Inhalt für alle -> INFORMATION, auch mit Prozentzahl
NOTICE_RE = re.compile(r"\b(terms( of (service|use))?|\w*bedingungen|agb|datenschutz\w*|privacy|confidentialit[ée]|"
                       r"conditions g[ée]n[ée]rales|(price|pricing|preis|tax|steuer)\w*\s+(updates?|changes?|[äa]nderung\w*|anpassung\w*)|"
                       r"preis[äa]nderung\w*|preisanpassung\w*|important updates?|wichtige (änderung|hinweis|information)\w*|"
                       r"(changes|updates?) to (our|your)|änderungen? (an|unserer|der)|"
                       r"(privacy|cookie|data|community) polic(y|ies)|(changes?|updates?) to [\w'’]+ polic(y|ies)|"
                       r"polic(y|ies) (updates?|changes?)|(datenschutz|nutzungs|community)richtlinie\w*|richtlinien[äa]nderung\w*)\b", re.I)
# Betreff spricht von etwas, das nur dir gehört ("your database", "deinem Account", "votre bulletin"): Leitfrage -> TRANSAKTION
PERSONAL_RE = re.compile(r"\b(your|dein\w*|ihr\w*|votre|vos)\b(\W+[\w'’-]+){0,4}?\W+(accounts?|konto|konten|compte|database|datenbank|"
                         r"submission|einreichung|report|bericht|rapport|bulletin|dossier|membership|mitgliedschaft|trial|"
                         r"testzeitraum|export|workspace|statement|kontoauszug|paket|sendung|colis|termin|rendez-vous)\b", re.I)
# Gegen-Signal: Produkt-News und Ratgeber im Betreff ("Your weekly report on AI", "Dein Konto wartet: Entdecke Neuheiten")
NEWSY_RE = re.compile(r"\b(news|neu\w*|new|nouveau\w*|tips|tipps|astuces|entdecke\w*|discover|webinar|guide|ratgeber)\b", re.I)
# Eigene Berichte ohne "your": "Weekly uptime report"; nur mit Zeitbezug UND Messgröße, sonst ist es ein Branchenbericht
OWN_REPORT_RE = re.compile(r"\b(weekly|monthly|daily|w[öo]chentlich\w*|monatlich\w*|t[äa]glich\w*|hebdomadaire|mensuel)\s+"
                           r"(uptime|usage|nutzungs\w*|monitoring|activity|aktivit[äa]ts\w*)\s+(report|bericht|rapport)\b", re.I)
PLATFORMS = ("linkedin", "facebook", "instagram", "twitter", "x.com", "github", "bandcamp", "researchgate", "slack", "discord")

def plattform_treffer(p, sender):
    """Name ("github"): Teilstring wie bisher. Domain ("x.com"): nur genau oder als Endung ("mail.x.com"), nicht "netflix.com"."""
    if "." not in p:
        return p in sender
    dom = sender.rpartition("@")[2].strip(" >")
    return dom == p or dom.endswith("." + p)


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

# Muster, die früher mitten in Funktionen standen (AP 2: Konstanten, damit golden.py sie für den TS-Port exportiert).
# Aufrufart steht dabei: match = am Anfang verankert, fullmatch = ganze Zeichenkette, sonst search.
WS_RE = re.compile(r"\s+")
PX_ATTR_RE = re.compile(r"^(\d+)(px)?$")                          # match: width-/height-Attribut
STYLE_WIDTH_RE = re.compile(r"(?<![-\w])width:(\d+)px")
STYLE_FLUID_RE = re.compile(r"(?:max-)?width:100%")
STYLE_HEIGHT_RE = re.compile(r"height:(\d+)px")
TAG_RE = re.compile(r"</?[a-zA-Z][^>]{0,200}>")
# linear: Leerraum vor der URL wird nicht mitgematcht (sonst O(n²) bei langen Leerzeichen-Folgen; clean() räumt ihn); keine geschachtelte "["
URL_IN_TEXT_RE = re.compile(r"\(\s*https?://\S+\s*\)?|https?://\S+\s*\)?")
BRACKET_RE = re.compile(r"\[[^\[\]]*\]")
GREETING_RE = re.compile(r"^(hi|hallo|hello|dear|liebe[r]?)\b", re.I)    # match
NON_WORD_RE = re.compile(r"\W+")                                  # split
CTA_BG_RE = re.compile(r"background(?:-color)?:(?!none|transparent|#fff\b|#ffffff|white)")
CTA_BG_HEX_RE = re.compile(r"background(?:-color)?:(#[0-9a-f]{3,6})")
HEX6_RE = re.compile(r"#[0-9a-fA-F]{6}\b")
TAX_BEFORE_RE = re.compile(r"(vat|mwst|ust|tva|tax|steuer|zins\w*|interest)\W{0,4}$", re.I)
YEAR_RE = re.compile(r"(19|20)\d{2}")                             # fullmatch
ZIP5_RE = re.compile(r"\d{5}")                                    # fullmatch
CITY_AFTER_RE = re.compile(r"\s+[A-ZÄÖÜ][a-zäöüéè]")              # match, direkt hinter dem Treffer
BRAND_FROM_RE = re.compile(r".+?\s+(?:from|von|de chez)\s+(.+)$")  # match
BRAND_PAREN_RE = re.compile(r".+?\s*\(([^)]+)\)$")                # match

# Alltag-Gruppen (ARCHITEKTUR §2), aus kind() in prototyp/template.html. Python benutzt sie nicht, nur der Port.
# Achtung: der Prototyp prüft BELEG vor BESTELLUNG.
ALLTAG_BELEG_RE = re.compile(r"rechnung|facture|invoice|beleg|receipt|statement|auszug|quittung", re.I)
ALLTAG_BESTELLUNG_RE = re.compile(r"commande|order|bestell|exp[ée]di|versand|shipped|livraison|delivery", re.I)


def clean(s):
    return WS_RE.sub(" ", INVISIBLE.sub(" ", s or "")).strip()


def _style(tag):
    return (tag.get("style") or "").replace(" ", "").lower()


def _width(img):
    """int (px), 'fluid' (100 %) oder None (unbekannt)."""
    w = (img.get("width") or "").strip().lower()
    m = PX_ATTR_RE.match(w)
    if m:
        return int(m.group(1))
    if w.endswith("%"):
        return "fluid"
    st = _style(img)
    m = STYLE_WIDTH_RE.search(st)
    if m:
        return int(m.group(1))
    if STYLE_FLUID_RE.search(st):
        return "fluid"
    return None


def _height(img):
    h = (img.get("height") or "").strip().lower()
    m = PX_ATTR_RE.match(h)
    if m:
        return int(m.group(1))
    m = STYLE_HEIGHT_RE.search(_style(img))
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
    t = TAG_RE.sub(" ", html.unescape(text or ""))   # nach dem Entschlüsseln können Tags auftauchen
    t = URL_IN_TEXT_RE.sub(" ", t)   # manche Klartext-Teile enthalten &auml;
    t = BRACKET_RE.sub(" ", t)
    t = UNSUB_RE.sub(" ", t)                     # "Abmelden"-Linktext gehört nicht in den Teaser
    lines = [clean(l) for l in t.splitlines()]
    lines = [l for l in lines if len(l) > 25 and not GREETING_RE.match(l)]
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
    brand_tokens = [t for t in NON_WORD_RE.split((brand or "").lower()) if len(t) > 3]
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
CTA_SKIP_I = re.compile(r"@|[•*·]{3,}|\b(mein|my|dein|your)\s+(konto|account|profil|profile)\b|"
                        r"^(support|hilfe|help|kontakt|contact|hier|here|ici|mehr|plus|more|faq|login|anmelden|"
                        r"instagram|facebook|linkedin|twitter|x|youtube|tiktok|pinterest|whatsapp|threads|reddit|discord|telegram|spotify|snapchat|mastodon|bluesky)$|"
                        r"d[ée]sinscri", re.I)
CTA_SKIP_REF = re.compile(r"^(?=.*\d)[0-9A-Z]+(?:-[0-9A-Z]+)+$")   # Referenz wie A1B2C3-D4E5F6, nur Großbuchstaben


class _AnyOf(tuple):
    """Mehrere Muster, Treffer wenn eines trifft. Ersetzt (?-i:…), das JavaScript nicht kennt."""
    def search(self, s):
        return next(filter(None, (r.search(s) for r in self)), None)


CTA_SKIP = _AnyOf((CTA_SKIP_I, CTA_SKIP_REF))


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
            has_bg = CTA_BG_RE.search(st) or hld.get("bgcolor")
            has_shape = "border-radius" in st or "padding" in st or "display:inline-block" in st
            if has_bg and (has_shape or hld.name in ("td", "a")):
                m = CTA_BG_HEX_RE.search(st)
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
        for m in HEX6_RE.finditer((tag.get("style") or "") + " " + (tag.get("bgcolor") or "")):
            s = _sat(m.group(0))
            if s is not None and s > 0.4:
                cnt[m.group(0).lower()] += 1
    return cnt.most_common(1)[0][0] if cnt else None


def extract_offer(subject, teaser, text):
    for src in (subject, teaser, (text or "")[:2500]):
        if not src:
            continue
        for m in OFFER_RE.finditer(src):
            if TAX_BEFORE_RE.search(src[max(0, m.start() - 15):m.start()]):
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
            if val.isalpha() or YEAR_RE.fullmatch(val):
                continue
            if ZIP5_RE.fullmatch(val) and CITY_AFTER_RE.match(window[tok.end():]):
                continue                     # Postleitzahl vor Ortsname, kein Code
            return val
    return None


def classify(sender, subject, text, preheader, offer, expiry, code, unsub, hero, bulk_header=False):
    s = {"WERBUNG": 0.0, "INFORMATION": 0.0, "TRANSAKTION": 0.0}   # persönliche Plattform-Hinweise = TRANSAKTION (Entscheidung 07.12.2026)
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
    # Nur-für-dich-Betreff schlägt Abmelde-Link und Massenversand-Header (Konto-Warnungen, eigene Berichte),
    # aber nicht ein Angebot oben ("15 % auf deine nächste Bestellung" bleibt WERBUNG)
    # Kommentar, Zitierung, Wochenrückblick im Betreff betreffen nur dich (Entscheidung 07.12.2026); Pflicht-Hinweise nicht
    personal = (PERSONAL_RE.search(subj) or OWN_REPORT_RE.search(subj)
                or (NOTIF_RE.search(subj) and not NOTICE_RE.search(subj))) and not offer_top \
        and not PROMO_RE.search(subj) and not NEWSY_RE.search(subj)
    if personal:
        s["TRANSAKTION"] += 4; sig["TRANSAKTION"] += 1
    if bulk_header and not code and not personal:          # List-Unsubscribe = Massenversand
        s["TRANSAKTION"] -= 2

    # Hinweis nur im Text oder Plattform-Absender: ohne Abmelde-Link persönlich, mit Abmelde-Link eher Massenversand (Digest)
    notif_to = "INFORMATION" if unsub and not personal else "TRANSAKTION"
    if NOTIF_RE.search(subj) or NOTIF_RE.search(body):
        s[notif_to] += 2; sig[notif_to] += 1
    if any(plattform_treffer(p, dom) for p in PLATFORMS):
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
        m = BRAND_FROM_RE.match(n)
        n = m.group(1) if m else n
        n = BRAND_NOISE.sub("", n).strip()
        m = BRAND_PAREN_RE.match(n)       # Person/Langname (Marke) -> Marke
        return m.group(1).strip() if m else n
    local, _, dom = (sender or "").partition("@")
    if GENERIC_LOCAL.match(local) and dom:
        parts = dom.split(".")
        return parts[-2].capitalize() if len(parts) >= 2 else dom
    return local or None


class Headers(dict):
    """Header-Namen ohne Groß-/Kleinschreibung (RFC 5322): Schlüssel klein, get() mit beliebiger Schreibweise.
    Bei gleichen Namen gewinnt der letzte, wie bei dict(msg.items())."""
    def __init__(self, items=()):
        super().__init__((str(k).lower(), v) for k, v in dict(items).items())

    def get(self, k, default=None):
        return super().get(k.lower(), default)


FREEMAIL_RE = re.compile(r"^(gmail\.com|googlemail\.com|proton\.me|protonmail\.(com|ch)|pm\.me|icloud\.com|me\.com|mac\.com|gmx\.(de|net|at|ch)|web\.de|outlook\.(com|de|fr)|hotmail\.(com|de|fr)|live\.(com|de|fr)|yahoo\.(com|de|fr)|t-online\.de|freenet\.de|orange\.fr|free\.fr|laposte\.net)$", re.I)


def is_personal(headers, sender, code):
    # persönlich = von Freemail-Adresse, Message-ID vom selben Anbieter, keine Listen-/Massen-/Auto-Merkmale, kein Code
    if code: return False
    if any(headers.get(h) for h in ("List-Unsubscribe", "List-Id", "List-Post")): return False
    if (headers.get("Precedence") or "").lower() in ("bulk", "list", "junk"): return False
    if (headers.get("Auto-Submitted") or "no").lower() != "no": return False
    dom = (sender or "").split("@")[-1].lower()
    if not FREEMAIL_RE.match(dom): return False
    mid = (re.search(r"@([\w.-]+)>?\s*$", headers.get("Message-ID") or "") or [None, ""])[1].lower()
    return mid == dom or mid.endswith("." + dom) or (mid == "mail.gmail.com" and dom in ("gmail.com", "googlemail.com"))


def parse(html, text, subject, sender, display_name=None, headers=None):
    headers = Headers(headers or {})
    soup = BeautifulSoup(html or "", "lxml")
    if not text and html:
        text = clean(soup.get_text(" "))
    brand = brand_name(display_name, sender)
    preheader = extract_preheader(soup)
    unsub = has_unsub_link(soup, text)
    hero = extract_hero(soup, brand)
    cta = extract_cta(soup, email.utils.parseaddr(headers.get("To") or "")[1] or None)   # Adresse, nicht Anzeigename
    notice = NOTICE_RE.search(subject or "")
    offer = None if notice else extract_offer(subject, preheader, text)      # 14 % Steuer ist kein Rabatt
    expiry = None if notice else extract_expiry(text, subject)
    code = detect_code(subject, text)
    uh = signals.unsub_header(headers)
    typ, conf, scores = classify(sender, subject, text, preheader, offer, expiry, code, unsub, hero, uh["present"])
    if conf == "low" and not uh["present"]:   # Im Zweifel Alltag: ein verpasster Code ist schlimmer als ein überflüssiger
        typ = "TRANSAKTION"
    ttl = TTL_RE.search(clean(text or "")[:3000]) if code else None
    return {
        "brand": brand, "title": subject, "teaser": extract_teaser(preheader, text),
        "preheader": bool(preheader), "hero": hero, "cta": cta, "accent": extract_accent(soup, cta),
        "offer": offer, "expiry": expiry, "code": bool(code), "code_value": code,
        "code_ttl_min": int(ttl.group(1)) if ttl else None, "unsub": unsub,
        "type": typ, "conf": conf, "scores": scores,
        "personal": is_personal(headers, sender, code),
        "signals": {
            "unsub_header": uh,
            "tracking": signals.tracking(soup, (sender or "").split("@")[-1]),
            "footer_sentence": signals.footer_sentence(text),
            "consent_trace": signals.consent_trace(subject, text),
            "auth": signals.auth_results(headers),
        },
    }


def eingabe(msg):
    """Argumente für parse() aus einer email.message (policy.default) = MailEingabe des TS-Ports."""
    html_part = msg.get_body(preferencelist=("html",))
    text_part = msg.get_body(preferencelist=("plain",))
    html = html_part.get_content() if html_part else ""
    text = text_part.get_content() if text_part else ""
    name, addr = email.utils.parseaddr(msg.get("From", ""))
    headers = {k.lower(): str(v) for k, v in msg.items()}   # bei doppelten Namen gewinnt der letzte
    headers.pop("authentication-results", None)              # ... außer hier: unten steht der fälschbare
    ar = next((str(v) for v in msg.get_all("Authentication-Results") or []
               if str(v).strip().lower().startswith("mx.google.com")), None)
    if ar is not None:
        headers["authentication-results"] = ar
    return {"html": html, "text": text, "subject": str(msg.get("Subject", "")), "sender": addr,
            "display_name": name or None, "headers": headers}


def parse_eml(path):
    with open(path, "rb") as f:
        msg = email.message_from_binary_file(f, policy=policy.default)
    return parse(**eingabe(msg))
