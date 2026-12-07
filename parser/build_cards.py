"""Mails -> Karten -> klickbarer Prototyp. Alles lokal.

    python -X utf8 -I parser/build_cards.py mails [mails2 ...]   # weitere Ordner werden mit eingelesen

Schreibt ORDNER/cards.json und ORDNER/prototyp.html (Daten eingebettet, daher im
ignorierten Mail-Ordner). Die Vorlage prototyp/template.html enthält keine Daten.
"""
import base64, email, glob, hashlib, json, math, os, re, sys, urllib.request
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
    if u.scheme not in ("http", "https") or TRACK_HOST.search(u.hostname or "") or TRACK_PARAM.search(src) \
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
