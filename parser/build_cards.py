"""Mails -> Karten -> klickbarer Prototyp. Alles lokal.

    python -X utf8 -I parser/build_cards.py mails [mails2 ...]   # weitere Ordner werden mit eingelesen

Schreibt ORDNER/cards.json und ORDNER/prototyp.html (Daten eingebettet, daher im
ignorierten Mail-Ordner). Die Vorlage prototyp/template.html enthält keine Daten.
"""
import base64, email, glob, hashlib, html, json, math, os, re, sys, urllib.request
from datetime import datetime, timedelta
from urllib.parse import unquote, urlparse
from email import policy
from email.utils import parsedate_to_datetime, parseaddr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardparser import parse_eml
from signals import TRACK_HOST, TRACK_PARAM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


LOCATION = re.compile(r"Standort|location|angekommen|verlassen|arrived|left", re.I)
# Kennungen pro Empfänger in der Bild-URL: dann wäre schon der eine Abruf eine "Öffnung"
PER_USER = re.compile(r"[?&/](e|email|uid|user_?id|subscriber\w*|recipient\w*|contact_?id)=", re.I)
HERO_MAX = 2_000_000


def cache_hero(src, folder, recipient=None):
    """Hero einmal pro URL (= Kampagne) laden und als data-URI zurückgeben; der Browser fragt nie bei der Marke an.
    None = nicht zeigen: Tracking-Host, Empfänger-Kennung in der URL, kein Bild, Laden fehlgeschlagen."""
    u = urlparse(src)
    # Backslash, Steuer- und Leerzeichen: Browser, urlparse und Netz-Stack lesen den Host dann verschieden
    if re.search(r"[\\\x00-\x20]", src) or u.scheme not in ("http", "https") or TRACK_HOST.search(u.hostname or "") or TRACK_PARAM.search(src) \
            or PER_USER.search(src) or (recipient and recipient in unquote(src).lower()):
        return None
    # ponytail: Kennungen ohne Parameternamen (langer Zufallspfad) erkennt das nicht; dann hilft nur Weglassen
    path = os.path.join(folder, ".hero", hashlib.sha1(src.encode()).hexdigest()[:16] + ".txt")
    if os.path.exists(path):
        return open(path, encoding="ascii").read()
    try:
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})   # ohne Cookies, ohne Referrer
        with urllib.request.urlopen(req, timeout=10) as r:
            typ, data = r.headers.get_content_type(), r.read(HERO_MAX + 1)
    except (OSError, ValueError):
        return None                       # nicht zwischengespeichert: beim nächsten Bau neuer Versuch
    if not typ.startswith("image/") or len(data) > HERO_MAX:
        return None
    uri = f"data:{typ};base64,{base64.b64encode(data).decode()}"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="ascii").write(uri)
    return uri


# Ganze Mail im Prototyp und in der App: nichts darf nachgeladen werden. Zwei Schichten:
# (1) entschaerfen() baut das HTML neu auf (nur erlaubte Elemente und Attribute, Bilder nur data:image/, CSS ohne url()
#     außer data:image/), (2) die CSP im <head> blockt, was trotzdem durchrutscht (auch DNS-Vorabfragen).
# Wichtig: Alles, was geprüft wird, wird danach genau so (maskiert) geschrieben. Der Browser sieht nie etwas anderes als die Prüfung.
SAFE_HEAD = ('<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; '
             'font-src data:; base-uri \'none\'; form-action \'none\'"><meta http-equiv="x-dns-prefetch-control" content="off">'
             '<meta name="referrer" content="no-referrer"><base target="_blank">')
_WS = " \t\n\f\r"
RAW_TEXT = frozenset("script style textarea title xmp iframe noembed noframes".split())
FOREIGN = frozenset(("svg", "math"))                                     # dort zählt "/>" als Ende
SKIP_TREE = FOREIGN | frozenset("template object applet".split())       # samt Inhalt weg
VOID_OK = frozenset("br hr img col wbr".split())
OK_TAGS = VOID_OK | frozenset(
    "a abbr address article aside b bdi bdo big blockquote caption center cite code colgroup dd del details dfn div dl dt em "
    "figcaption figure font footer h1 h2 h3 h4 h5 h6 header i ins kbd li main mark nav ol p pre q s samp section small span "
    "strike strong sub summary sup table tbody td tfoot th thead time tr tt u ul var".split())
OK_ATTRS = frozenset(
    "id class title alt lang dir role align valign width height bgcolor color border cellpadding cellspacing colspan rowspan "
    "nowrap face size hspace vspace span start type abbr scope headers aria-label aria-hidden".split())
ENTITIES = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "colon": ":", "Tab": "\t", "NewLine": "\n", "sol": "/",
            "lpar": "(", "rpar": ")", "hellip": "\u2026", "mdash": "\u2014", "ndash": "\u2013", "lsquo": "\u2018", "rsquo": "\u2019",
            "ldquo": "\u201c", "rdquo": "\u201d", "trade": "\u2122", "euro": "\u20ac", "bull": "\u2022"}
ENTITIES.update(zip(  # Latin-1 U+00A0..U+00FF in dieser Reihenfolge
    ("nbsp iexcl cent pound curren yen brvbar sect uml copy ordf laquo not shy reg macr deg plusmn sup2 sup3 acute micro para middot "
     "cedil sup1 ordm raquo frac14 frac12 frac34 iquest Agrave Aacute Acirc Atilde Auml Aring AElig Ccedil Egrave Eacute Ecirc Euml "
     "Igrave Iacute Icirc Iuml ETH Ntilde Ograve Oacute Ocirc Otilde Ouml times Oslash Ugrave Uacute Ucirc Uuml Yacute THORN szlig "
     "agrave aacute acirc atilde auml aring aelig ccedil egrave eacute ecirc euml igrave iacute icirc iuml eth ntilde ograve oacute "
     "ocirc otilde ouml divide oslash ugrave uacute ucirc uuml yacute thorn yuml").split(), map(chr, range(0xA0, 0x100))))
_ENT_RE = re.compile(r"&(?:#([xX][0-9a-fA-F]{1,10}|[0-9]{1,12});?|([A-Za-z]+);)")
_COMMENT_END = re.compile(r"--!?>")
_HREF_OK = re.compile(r"(?:https?:|mailto:|tel:|#)", re.I | re.A)
_CSS_ESC = re.compile(r"\\(?:([0-9a-fA-F]{1,6})(?:\r\n|[ \t\n\f\r])?|([^\n\r\f]))")
_CSS_DATA_URL = re.compile(r"(^|[^a-z0-9_])url[ \t\n\f\r]*\([ \t\n\f\r]*[\"']?[ \t\n\f\r]*data:image/")
_CSS_FORBIDDEN = re.compile(r"(^|[^a-z0-9_])(?:url|src|image|image-set|cross-fade|element|paint|expression)[ \t\n\f\r]*\(|@import|@namespace"
                            r"|-moz-binding|behavior[ \t\n\f\r]*:|javascript:")


def _lower(s):
    return s.translate({c: c + 32 for c in range(65, 91)})                # nur ASCII, Länge bleibt gleich


def _cp(n):
    return "\ufffd" if n == 0 or n > 0x10FFFF or 0xD800 <= n <= 0xDFFF else chr(n)


def _unent(v):
    """Entities wie der Browser, aber nur eine kleine Tabelle. Unbekanntes bleibt Text und wird beim Schreiben maskiert,
    der Browser sieht also genau das, was hier geprüft wurde."""
    def f(m):
        if m.group(1):
            return _cp(int(m.group(1)[1:], 16) if m.group(1)[0] in "xX" else int(m.group(1)))
        return ENTITIES.get(m.group(2), m.group(0))
    return _ENT_RE.sub(f, v)


def _esc(v):
    return v.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


def _url(v):
    """Wie der URL-Parser: Steuerzeichen/Leerzeichen am Rand weg, Tab und Zeilenumbruch überall weg."""
    return re.sub(r"[\t\n\r]", "", v.strip("".join(map(chr, range(33)))))


def _css_bad(chunk):
    d = _CSS_ESC.sub(lambda m: _cp(int(m.group(1), 16)) if m.group(1) else m.group(2), chunk)
    d = _lower(d)
    if "\\" not in chunk:                      # mit Escapes (\22 = Quote) ist "data:image/" nicht verlässlich: keine Ausnahme
        d = _CSS_DATA_URL.sub(r"\1", d)
    return bool(_CSS_FORBIDDEN.search(d))


def _css(s):
    """CSS ohne Kommentare; Teile (zwischen ; { }), die nach Entschlüsseln der CSS-Escapes etwas laden könnten, fallen weg."""
    out, cur, i, n, depth = [], [], 0, len(s), 0

    def flush():
        c = "".join(cur)
        cur.clear()
        out.append("" if c and _css_bad(c) else c)
    while i < n:
        c = s[i]
        if s.startswith("/*", i):
            e = s.find("*/", i + 2)
            cur.append(" ")                                              # Kommentar trennt Tokens: u/**/rl( ist kein url(
            i = n if e < 0 else e + 2
        elif c in "\"'":
            j = i + 1
            while j < n and s[j] != c and s[j] not in "\n\r\f":
                j += 2 if s[j] == "\\" else 1
            if j < n and s[j] == c:
                j += 1
            cur.append(s[i:j])
            i = min(j, n)
        elif c == "\\":
            cur.append(s[i:i + 2])
            i += 2
        elif c in ";{}" and depth == 0:
            flush()
            out.append(c)
            i += 1
        else:
            if c == "(":
                depth += 1
            elif c == ")" and depth:
                depth -= 1
            cur.append(c)
            i += 1
    flush()
    return "".join(out).replace("<", "\\3c ")


def _tag(s, i):
    """Start-/End-Tag ab dem ersten Namenszeichen nach den Regeln des HTML-Tokenizers (Quotes, unquoted, '/' als Trenner).
    Rückgabe (name, [(attr, wert)], end) oder None bei Dateiende im Tag (der Browser verwirft das Tag)."""
    n, j = len(s), i
    while j < n and s[j] not in _WS + "/>":
        j += 1
    name, attrs, seen = _lower(s[i:j]), [], set()
    while True:
        while j < n and s[j] in _WS + "/":
            j += 1
        if j >= n:
            return None
        if s[j] == ">":
            return name, attrs, j + 1
        k, j = j, j + 1
        while j < n and s[j] not in _WS + "/>=":
            j += 1
        an, val = _lower(s[k:j]), ""
        while j < n and s[j] in _WS:
            j += 1
        if j < n and s[j] == "=":
            j += 1
            while j < n and s[j] in _WS:
                j += 1
            if j >= n:
                return None
            if s[j] in "\"'":
                e = s.find(s[j], j + 1)
                if e < 0:
                    return None
                val, j = s[j + 1:e], e + 1
            else:
                k = j
                while j < n and s[j] not in _WS + ">":
                    j += 1
                val = s[k:j]
        if an not in seen:
            seen.add(an)
            attrs.append((an, val))


def _letter(c):
    return c != "" and c.isascii() and c.isalpha()


def _tokens(s):
    """('text', t) | ('open', name, attrs, selbstschließend) | ('close', name) | ('raw', name, inhalt)"""
    s = s.replace("\x00", "�")           # NUL: der Browser macht U+FFFD daraus, @imp<NUL>ort würde die Prüfung umgehen
    ls, i, n = _lower(s), 0, len(s)
    while i < n:
        j = s.find("<", i)
        if j < 0:
            yield ("text", s[i:])
            return
        if j > i:
            yield ("text", s[i:j])
        i = j
        c, c2 = s[i + 1:i + 2], s[i + 2:i + 3]
        if s.startswith("<!--", i):
            if s.startswith("<!-->", i):
                i += 5
            elif s.startswith("<!--->", i):
                i += 6
            else:
                m = _COMMENT_END.search(s, i + 4)          # eine Suche, sonst quadratisch bei vielen Kommentaren
                i = m.end() if m else n
        elif c in ("!", "?") or (c == "/" and not _letter(c2) and c2 not in (">", "")):
            k = s.find(">", i)                                           # Doctype, CDATA, <?..>, </ x>: wie ein Kommentar
            i = n if k < 0 else k + 1
        elif c == "/" and c2 == ">":
            i += 3
        elif c == "/" and c2 == "":
            return
        elif c == "/" or _letter(c):
            t = _tag(s, i + (2 if c == "/" else 1))
            if t is None:
                return
            name, attrs, i = t
            if c == "/":
                yield ("close", name)
                continue
            yield ("open", name, attrs, s[i - 2] == "/")
            if name in RAW_TEXT:
                k = i
                while True:
                    k = ls.find("</" + name, k)
                    if k < 0 or s[k + 2 + len(name):k + 3 + len(name)] in ("", "/", ">") + tuple(_WS):
                        break
                    k += 2
                k = n if k < 0 else k
                yield ("raw", name, s[i:k])
                i = k
        else:
            yield ("text", "<")
            i += 1


def _attrs(name, attrs, lokal):
    out = []
    for an, raw in attrs:
        v = _unent(raw)
        if an == "style":
            v = _css(v)
        elif an == "href":
            v = _url(v) if name == "a" else ""
            if not _HREF_OK.match(v):
                continue
        elif an == "src":
            v = _url(v)
            v = lokal.get(v) or lokal.get(raw) or v
            if name != "img" or _lower(v[:11]) != "data:image/":
                continue
        elif an not in OK_ATTRS:
            continue
        out.append(f' {an}="{_esc(v)}"')
    return "".join(out)


def entschaerfen(html_text, lokal=None):
    """Mail-HTML -> HTML, das nichts nachlädt. lokal: {Adresse: data-URI} für Bilder, die schon auf dem Gerät liegen (Hero, cid:)."""
    lokal, out, body, skip, depth = lokal or {}, [], None, None, 0
    for t in _tokens(html_text):
        k = t[0]
        if skip:
            if k in ("open", "close") and t[1] == skip:
                if k == "open" and not (t[3] and skip in FOREIGN):
                    depth += 1
                elif k == "close":
                    depth -= 1
                if depth == 0:
                    skip = None
        elif k == "text":
            out.append(t[1].replace("<", "&lt;"))
        elif k == "raw":
            if t[1] == "style":
                out.append("<style>" + _css(t[2]) + "</style>")
        elif k == "open":
            name = t[1]
            if name in SKIP_TREE and not (t[3] and name in FOREIGN):
                skip, depth = name, 1
            elif name == "body" and body is None:
                body = _attrs(name, t[2], lokal)
            elif name in OK_TAGS:
                out.append("<" + name + _attrs(name, t[2], lokal) + ">")
        elif t[1] in OK_TAGS and t[1] not in VOID_OK:
            out.append("</" + t[1] + ">")
    return "<html><head>" + SAFE_HEAD + "</head><body" + (body or "") + ">" + "".join(out) + "</body></html>"


def mail_html(msg, local=None):
    """Mail als eigenständiges HTML für ein iframe/WebView. local: {Original-URL: data-URI} (zwischengespeicherter Hero)."""
    body = msg.get_body(preferencelist=("html", "plain"))
    try:
        text = body.get_content() if body else ""
    except (LookupError, ValueError):
        return None
    if body and body.get_content_type() == "text/plain":
        text = f'<pre style="white-space:pre-wrap;font:15px/1.5 system-ui,sans-serif;margin:16px">{html.escape(text)}</pre>'
    lokal = dict(local or {})
    for part in msg.walk():                   # cid:-Bilder liegen in der Mail, also lokal
        cid = (part.get("Content-ID") or "").strip("<>")
        if cid and part.get_content_maintype() == "image" and "cid:" + cid in text:
            lokal["cid:" + cid] = f"data:{part.get_content_type()};base64,{base64.b64encode(part.get_payload(decode=True)).decode()}"
    return entschaerfen(text, lokal)


def brand_stats(cards):
    """Folge-ich-Zahlen je Marke, nur aus Mails mit Gmail-Labels (API-Abruf). Fenster = Zeitraum der geholten Mails."""
    cs = [c for c in cards if c.get("unread") is not None and c["date"] and (c["unsub"] or c["signals"]["unsub_header"]["present"])]
    if not cs:
        return {}
    dates = [datetime.fromisoformat(c["date"]) for c in cs]
    start, end = min(dates), max(dates)
    weeks = max(1, math.ceil((end - start).days / 7))
    out = {}
    for b in {c["brand"] for c in cs}:
        mine = [(d, c) for d, c in zip(dates, cs) if c["brand"] == b]
        first = min(d for d, _ in mine)
        out[b] = {
            "n": len(mine), "window_weeks": weeks,
            "per_week": round(len(mine) / weeks, 1),
            "read_share": round(sum(not c["unread"] for _, c in mine) / len(mine), 2),
            "weeks": [sum(min(weeks - 1, (d - start).days // 7) == i for d, _ in mine) for i in range(weeks)],
            # "seit" nur, wenn die erste Mail klar im Fenster liegt; sonst kennen wir den Anfang nicht
            **({"first": first.isoformat()} if first - start > timedelta(days=7) else {}),
        }
    return out


def main(folder, *extra):
    split = {}
    sp = os.path.join(folder, "split.csv")
    if os.path.exists(sp):
        split = dict(l.rsplit(",", 1) for l in open(sp, encoding="utf-8").read().split("\n")[1:] if l)
    gmail_labels = {}
    for f in (folder, *extra):
        lf = os.path.join(f, "labels_gmail.json")
        if os.path.exists(lf):
            gmail_labels.update(json.load(open(lf, encoding="utf-8")))
    cards = []
    for path in sorted(p for f in (folder, *extra) for p in glob.glob(os.path.join(f, "*.eml"))):
        name = os.path.basename(path)
        with open(path, "rb") as f:
            msg = email.message_from_binary_file(f, policy=policy.default)
        if LOCATION.search(msg.get("Subject", "")) and "apple.com" in (msg.get("From") or ""):
            continue                          # "Wo ist?"-Standortmeldungen: weder Feed noch Alltag
        card = parse_eml(path)
        card.pop("scores", None)
        card["file"] = name
        card["part"] = split.get(name) or os.path.basename(os.path.dirname(path))
        card["sender"] = parseaddr(msg.get("From", ""))[1].lower()
        try:
            card["date"] = parsedate_to_datetime(msg["Date"]).isoformat()
        except (TypeError, ValueError):
            card["date"] = None
        card["hero_blocked"] = False
        orig = card["hero"]["src"] if card["hero"] else None
        # In die Mail eingebettete Bilder (cid:) als data-URI mitgeben, das lädt nichts nach
        if card["hero"] and card["hero"]["src"].startswith("cid:"):
            cid = card["hero"]["src"][4:]
            for part in msg.walk():
                if (part.get("Content-ID") or "").strip("<>") == cid:
                    b64 = base64.b64encode(part.get_payload(decode=True)).decode()
                    card["hero"]["src"] = f"data:{part.get_content_type()};base64,{b64}"
                    break
        if card["hero"] and not card["hero"]["src"].startswith("data:"):
            uri = cache_hero(card["hero"]["src"], folder, parseaddr(msg.get("Delivered-To") or msg.get("To", ""))[1].lower())
            card["hero_blocked"] = uri is None
            card["hero"]["src"] = uri or ""          # Original-URL nicht in den Prototyp: nichts kann sie laden
        card["body"] = mail_html(msg, {orig: card["hero"]["src"]} if card["hero"] and card["hero"]["src"] else None)
        lab = gmail_labels.get(os.path.splitext(name)[0])
        card["unread"] = None if lab is None else "UNREAD" in lab
        cards.append(card)
    cards.sort(key=lambda c: c["date"] or "", reverse=True)
    # gleiche Marke, andere Schreibweise ("Zahlfix" aus der Domain, "ZahlFix" aus dem Anzeigenamen): eine Schreibweise
    spell = {}
    for c in cards:
        k = (c["brand"] or "").lower()
        if k not in spell or spell[k] == spell[k].capitalize():
            spell[k] = c["brand"]
    for c in cards:
        c["brand"] = spell.get((c["brand"] or "").lower(), c["brand"])
    data = json.dumps(cards, ensure_ascii=False)
    open(os.path.join(folder, "cards.json"), "w", encoding="utf-8").write(json.dumps(cards, ensure_ascii=False, indent=1))
    st = os.path.join(folder, "brandstats.json")
    stats = json.load(open(st, encoding="utf-8")) if os.path.exists(st) else {}
    stats.update(brand_stats(cards))          # aus Gmail-Labels berechnet schlägt Handeintrag
    stats = json.dumps(stats, ensure_ascii=False)
    tpl = open(os.path.join(ROOT, "prototyp", "template.html"), encoding="utf-8").read()
    # ponytail: </ im JSON entschärfen reicht, solange die Daten nur in einem <script> landen
    open(os.path.join(folder, "prototyp.html"), "w", encoding="utf-8").write(
        tpl.replace("/*CARDS*/[]", data.replace("</", "<\\/")).replace("/*STATS*/{}", stats.replace("</", "<\\/")))
    print(len(cards), "Karten ->", os.path.join(folder, "prototyp.html"))


if __name__ == "__main__":
    main(*sys.argv[1:])
