"""Golden-Dateien für den TypeScript-Port (ARCHITEKTUR §5). Python ist die Referenz.

    python -X utf8 -I parser/golden.py fixtures/eml              # öffentlich -> fixtures/golden/
    python -X utf8 -I parser/golden.py mails_api                 # privat     -> mails_api/golden/
    python -X utf8 -I parser/golden.py ORDNER ZIEL

Pro .eml: NAME.eingabe.json (MailEingabe + Datum, Absender, Anhänge, Inline-Bilder), NAME.karte.json (parse(), Schlüssel
sortiert), NAME.mail.html (build_cards.mail_html). Pro Lauf: muster.json (alle Muster-Konstanten, reines ASCII) und
adressen.json (parseaddr-Tabelle). Ein Ziel außerhalb von fixtures/golden muss von git ignoriert sein; der Lauf druckt
nur Zählungen, Dateinamen und Feldnamen, nie Inhalte.
"""
import email, glob, json, os, re, subprocess, sys
from collections import Counter
from email import policy
from email.utils import parseaddr, parsedate_to_datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_cards, cardparser, signals

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC_SRC = os.path.join(ROOT, "fixtures", "eml")
PUBLIC_DST = os.path.join(ROOT, "fixtures", "golden")
SUFFIXE = (".eingabe.json", ".karte.json", ".mail.html")
FLAGS = ((re.I, "i"), (re.M, "m"), (re.S, "s"), (re.X, "x"))
TEXTE = {"SAFE_HEAD"}                          # Text-Konstanten nur nach Liste (ROOT u. a. enthielte lokale Pfade)
NICHT_EXPORTIERT = [                           # Muster direkt im Funktionsrumpf; der Port muss sie selbst nachbauen
    "signals.unsub_header: <(https?://[^>]+)> und <(mailto:[^>]+)>, findall",
    "signals._int: \\s*(\\d+), match",
    "signals.footer_sentence: \\s+ -> ' '",
    "signals.auth_results: \\b(spf|dmarc)=(\\w+) (aus f-String), @([\\w.-]+), \\bdkim=(\\w+)[^;]*?header\\.[id]=@?([\\w.-]+)",
    "build_cards: Mengen RAW_TEXT, FOREIGN, SKIP_TREE, VOID_OK, OK_TAGS, OK_ATTRS, ENTITIES und Muster _ENT_RE, _HREF_OK, _CSS_* (entschaerfen)",
]
ADRESSEN = ["Name <a@b.example>", '"Nachname, Vorname" <a@b.example>', "a@b.example (Name)", "a@b.example", "<a@b.example>",
            "", "kein at", "Name <a@b.example>, Zweite <c@d.example>", "a@b.example, c@d.example", '"Zitat \\" drin" <a@b.example>',
            "Mühlenbäckerei Kröger <news@kroeger-muehle.example>", "=?utf-8?q?M=C3=BChle?= <a@b.example>", "Name<a@b.example>",
            "  Name   <a@b.example>  ", "Name <A@B.Example>", "<>", "Name <a@b.example", '"" <a@b.example>', "a@b@c.example"]


def _muster(p):
    return {"muster": p.pattern, "schalter": "".join(c for f, c in FLAGS if p.flags & f)}


def muster():
    """Jede Konstante in GROSSBUCHSTABEN aus signals, cardparser, build_cards, die ein Muster, eine Musterliste
    (Treffer, wenn eines trifft, in Reihenfolge), eine Wortliste, eine Zahl oder ein freigegebener Text ist."""
    out, quelle = {}, {}
    for mod in (signals, cardparser, build_cards):
        for name, v in vars(mod).items():
            if not name.isupper() or name.endswith("_PATTERNS"):     # *_PATTERNS = Quelltext von *_RE
                continue
            if isinstance(v, re.Pattern):
                e = _muster(v)
            elif isinstance(v, (list, tuple)) and v and all(isinstance(x, re.Pattern) for x in v):
                e = {"jedes": [_muster(x) for x in v]}
            elif isinstance(v, (list, tuple)) and v and all(isinstance(x, str) for x in v):
                e = {"woerter": list(v)}
            elif isinstance(v, int) and not isinstance(v, bool):
                e = {"zahl": v}
            elif isinstance(v, str) and name in TEXTE:
                e = {"text": v}
            else:
                continue
            if name in out:
                if quelle[name] is not v:
                    sys.exit(f"Name doppelt mit anderem Wert: {name}")
                continue                                              # importiert (build_cards: TRACK_HOST)
            out[name], quelle[name] = {"modul": mod.__name__, **e}, v
    return {"_nicht_exportiert": NICHT_EXPORTIERT, **dict(sorted(out.items()))}


def adressen():
    return {"python": sys.version.split()[0], "faelle": [{"eingabe": s, "ergebnis": list(parseaddr(s))} for s in ADRESSEN]}


def eingabe_json(msg):
    e = cardparser.eingabe(msg)
    try:
        datum = int(parsedate_to_datetime(msg["Date"]).timestamp() * 1000)
    except (TypeError, ValueError):
        datum = None
    inline, anhaenge = [], []
    for part in msg.walk():
        cid = (part.get("Content-ID") or "").strip().strip("<>")
        benutzt = bool(cid) and "cid:" + cid in e["html"]
        if cid and part.get_content_maintype() == "image":
            inline.append({"cid": cid, "mime": part.get_content_type()})
        if part.get_filename() and not benutzt:
            anhaenge.append(part.get_filename())
    return {"eingabe": e, "datum": datum, "absender": e["sender"].lower(), "inline": inline, "anhaenge": anhaenge}


def ignoriert(path):
    try:
        return subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0
    except OSError:
        return False                           # ohne git kein Beweis: privat nicht schreiben


def dump(path, obj, **kw):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, sort_keys=True, **kw)
        f.write("\n")


def main(src, dst=None):
    src = os.path.abspath(src)
    public = os.path.normcase(src) == os.path.normcase(PUBLIC_SRC)
    dst = os.path.abspath(dst or (PUBLIC_DST if public else os.path.join(src, "golden")))
    if not (public and os.path.normcase(dst) == os.path.normcase(PUBLIC_DST)) and not ignoriert(os.path.join(dst, "x.json")):
        sys.exit(f"Abbruch: {os.path.relpath(dst, ROOT)} ist nicht von git ignoriert (private Golden-Dateien gehören nicht ins Repo).")
    os.makedirs(dst, exist_ok=True)
    for f in os.listdir(dst):                  # alte Dateien weg, damit umbenannte Mails nicht doppelt liegen
        if f.endswith(SUFFIXE):
            os.remove(os.path.join(dst, f))
    dump(os.path.join(dst, "muster.json"), muster())               # ensure_ascii: unsichtbare Zeichen als \uXXXX
    dump(os.path.join(dst, "adressen.json"), adressen())
    if public:                                 # Angriffsfälle für entschaerfen: Eingaben von Hand, Ausgabe vom Referenz-Parser
        pfad = os.path.join(dst, "entschaerfen.json")
        with open(pfad, encoding="utf-8") as f:
            faelle = json.load(f)
        for fall in faelle:
            fall["ausgabe"] = build_cards.entschaerfen(fall["html"], fall.get("lokal"))
        dump(pfad, faelle)
    n, fehler, felder = 0, [], Counter()
    for path in sorted(glob.glob(os.path.join(src, "*.eml"))):
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, "rb") as f:
                msg = email.message_from_binary_file(f, policy=policy.default)
            ein = eingabe_json(msg)
            karte = cardparser.parse(**ein["eingabe"])
            body = build_cards.mail_html(msg)
        except Exception as ex:                # Fehler nur mit Namen, die Meldung kann Mailtext enthalten
            fehler.append(f"{name}: {type(ex).__name__}")
            continue
        base = os.path.join(dst, name)
        dump(base + ".eingabe.json", ein, ensure_ascii=False)
        dump(base + ".karte.json", karte, ensure_ascii=False)
        if body is None:
            fehler.append(f"{name}: mail_html None")
        else:
            with open(base + ".mail.html", "w", encoding="utf-8", newline="") as f:
                f.write(body)
        n += 1
        felder.update(k for k, v in karte.items() if v not in (None, False, ""))
        felder.update("signals." + k for k, v in karte["signals"].items() if v not in (None, False, ""))
        felder["type=" + karte["type"]] += 1
    print(f"{n} Mails -> {os.path.relpath(dst, ROOT)} ({'öffentlich' if public else 'privat'})")
    print("gesetzte Felder:", ", ".join(f"{k} {v}" for k, v in sorted(felder.items())))
    for x in fehler:
        print("Fehler", x)


if __name__ == "__main__":
    if not 2 <= len(sys.argv) <= 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
