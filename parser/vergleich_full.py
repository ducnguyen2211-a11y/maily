"""Gleicht Gmail format=full mit der rohen .eml ab, bevor gmail.ts gebaut wird (ARCHITEKTUR §4, AP 2).

    python -X utf8 -I parser/vergleich_full.py mails_api

Für jede ORDNER/<Gmail-ID>.eml (von fetch_eml.py) wird die Mail mit format=full geholt (nur gmail.readonly, über
fetch_eml.service(); 60 Quota-Einheiten je Mail, ändert keine Labels). Daraus entsteht die Parser-Eingabe nach den
Regeln aus §4 (waehleTeil, Zeichensatz, kopfwert, parseAdresse) und wird mit cardparser.eingabe(rohe .eml) verglichen,
danach auch die beiden Karten. Ausgabe: nur Zählungen je Feld, Zeichensatz- und Header-Namen; keine Inhalte.
"""
import base64, codecs, email, glob, os, re, sys
from collections import Counter, defaultdict
from email import policy
from email.message import Message
from email.utils import parseaddr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cardparser

ID_RE = re.compile(r"^[0-9a-f]{16}$")
TABELLE = {"utf-8", "us-ascii", "iso-8859-1", "iso-8859-15", "windows-1252"}   # kern/zeichensatz.ts
PARSER_KOEPFE = ("from", "to", "subject", "list-unsubscribe", "list-unsubscribe-post", "authentication-results")
EW_RE = re.compile(r"=\?([^?]+)\?([bBqQ])\?([^?]*)\?=")
stat = defaultdict(Counter)


def codec(cs):
    try:
        return codecs.lookup(cs).name
    except LookupError:
        stat["zeichensatz"]["unbekannt->utf-8"] += 1
        return "utf-8"


def kopfwert(roh):
    """§4: Zeilenumbrüche entfalten, RFC-2047-Wörter dekodieren (Leerraum zwischen zwei Wörtern entfällt)."""
    v = re.sub(r"\r?\n(?=[ \t])", "", roh)
    v = re.sub(r"(\?=)[ \t]+(?==\?)", r"\1", v)

    def dec(m):
        cs, art, data = m.groups()
        if art in "bB":
            raw = base64.b64decode(data + "=" * (-len(data) % 4))
        else:
            raw = re.sub(rb"=([0-9A-Fa-f]{2})", lambda x: bytes([int(x.group(1), 16)]), data.replace("_", " ").encode("latin-1", "replace"))
        return raw.decode(codec(cs.split("*")[0]), "replace")
    return EW_RE.sub(dec, v)


def koepfe(part):
    return {h["name"].lower(): h["value"] for h in part.get("headers") or []}


def ctype(part):
    m = Message()
    m["Content-Type"] = koepfe(part).get("content-type") or part.get("mimeType") or "text/plain"
    return m


def waehle_teil(part, sub):
    """Nachbau von get_body(preferencelist=(sub,)): Tiefensuche, Anhänge überspringen, bei related nur die Wurzel."""
    hs = koepfe(part)
    if hs.get("content-disposition", "").split(";")[0].strip().lower() == "attachment":
        return None
    mt = (part.get("mimeType") or "").lower()
    if mt == "text/" + sub:
        return part
    if not mt.startswith("multipart/"):
        return None
    kids = part.get("parts") or []
    if mt == "multipart/related":
        start = ctype(part).get_param("start")
        root = next((k for k in kids if koepfe(k).get("content-id") == start), None) if start else None
        kids = [root or kids[0]] if kids else []
    for k in kids:
        hit = waehle_teil(k, sub)
        if hit:
            return hit
    return None


def inhalt(part, hole_anhang):
    if part is None:
        return ""
    body = part.get("body") or {}
    if "data" in body:
        data = base64.urlsafe_b64decode(body["data"] + "=" * (-len(body["data"]) % 4))
    elif body.get("attachmentId"):
        stat["textteil"]["nur_attachmentId"] += 1
        data = hole_anhang(body["attachmentId"])
    else:
        data = b""
    cs = (ctype(part).get_content_charset() or "").lower()
    stat["zeichensatz"][cs or "(keiner, als utf-8)"] += 1
    name = codec(cs or "utf-8")
    if name not in {codecs.lookup(c).name for c in TABELLE}:
        stat["zeichensatz"]["ausserhalb_tabelle"] += 1
    return data.decode(name, "replace")


def eingabe_full(full, hole_anhang):
    p = full["payload"]
    roh = [(h["name"], h["value"]) for h in p.get("headers") or []]
    headers = {k.lower(): kopfwert(v) for k, v in roh}
    headers.pop("authentication-results", None)
    ar = next((kopfwert(v) for k, v in roh if k.lower() == "authentication-results" and v.strip().lower().startswith("mx.google.com")), None)
    if ar is not None:
        headers["authentication-results"] = ar
    name, addr = parseaddr(headers.get("from", ""))
    return {"html": inhalt(waehle_teil(p, "html"), hole_anhang), "text": inhalt(waehle_teil(p, "plain"), hole_anhang),
            "subject": headers.get("subject", ""), "sender": addr, "display_name": name or None, "headers": headers}


def gleich(feld, a, b):
    if a == b:
        stat[feld]["gleich"] += 1
    elif isinstance(a, str) and isinstance(b, str) and a.replace("\r\n", "\n") == b.replace("\r\n", "\n"):
        stat[feld]["nur_zeilenenden"] += 1
    elif isinstance(a, str) and isinstance(b, str) and a.split() == b.split():
        stat[feld]["nur_leerraum"] += 1
    else:
        stat[feld]["ungleich"] += 1


def vergleiche(msg, full, hole_anhang):
    e, f = cardparser.eingabe(msg), eingabe_full(full, hole_anhang)
    for k in ("html", "text", "subject", "sender", "display_name"):
        gleich(k, e[k], f[k])
    for k in sorted(set(e["headers"]) | set(f["headers"])):
        feld = "header:" + k if k in PARSER_KOEPFE else "header:andere"
        if k not in f["headers"]:
            stat[feld]["fehlt_in_full"] += 1
        elif k not in e["headers"]:
            stat[feld]["fehlt_in_eml"] += 1
        else:
            gleich(feld, e["headers"][k], f["headers"][k])
    ke, kf = cardparser.parse(**e), cardparser.parse(**f)
    for k in sorted(ke):
        if k == "signals":
            for s in sorted(ke[k]):
                stat["karte"]["signals." + s + (" gleich" if ke[k][s] == kf[k][s] else " UNGLEICH")] += 1
        else:
            stat["karte"][k + (" gleich" if ke[k] == kf[k] else " UNGLEICH")] += 1


def main(folder):
    import fetch_eml                             # erst hier: braucht die Google-Pakete und credentials.json
    gm = fetch_eml.service().users().messages()
    for path in sorted(glob.glob(os.path.join(folder, "*.eml"))):
        mid = os.path.splitext(os.path.basename(path))[0]
        if not ID_RE.match(mid):
            stat["mails"]["übersprungen (Name keine Gmail-ID)"] += 1
            continue
        try:
            with open(path, "rb") as fh:
                msg = email.message_from_binary_file(fh, policy=policy.default)
            full = gm.get(userId="me", id=mid, format="full").execute(num_retries=6)
            hole = lambda aid: base64.urlsafe_b64decode(
                gm.attachments().get(userId="me", messageId=mid, id=aid).execute(num_retries=6)["data"])
            vergleiche(msg, full, hole)
            stat["mails"]["verglichen"] += 1
        except Exception as ex:                  # nur der Fehlername: Meldungen können Inhalte enthalten
            stat["mails"]["Fehler " + type(ex).__name__] += 1
    for feld in sorted(stat):
        print(f"{feld}: " + ", ".join(f"{k} {v}" for k, v in sorted(stat[feld].items())))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
