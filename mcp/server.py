"""MCP-Server (stdio), nur lesend, kein Netz. Tools: parse_email, classify, measure.

Start:  python -I mcp/server.py        (Wurzelordner: Umgebungsvariable MAILY_ROOT, Standard fixtures/eml)
Hinweis: classify nutzt die Regeln aus parser/cardparser.py. Spaeter kann ein Klassifikator (AP 16)
davor eingehaengt werden; fehlt er, bleiben die Regeln.
"""
import csv, email, functools, os, re, sys
from collections import defaultdict
from email import policy
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "parser"))     # -I entfernt den Skriptordner, daher explizit
import cardparser                            # noqa: E402
from mcp.server.fastmcp import FastMCP       # noqa: E402

TYPEN = ("WERBUNG", "INFORMATION", "TRANSAKTION")
MAX_BYTES = 10 * 1024 * 1024
mcp = FastMCP("maily")


class PfadVerboten(Exception): pass
class ZuGross(Exception): pass
class EingabeFehler(Exception): pass


def _root():
    return Path(os.environ.get("MAILY_ROOT") or REPO / "fixtures" / "eml").resolve()


def _safe(p):
    """Relativ zum Wurzelordner aufloesen; realpath loest Symlinks und '..' auf, dann Praefix pruefen."""
    root = _root()
    if not isinstance(p, str) or not p or "\0" in p:
        raise PfadVerboten()
    full = Path(os.path.realpath(root / p))          # absoluter p ersetzt root, wird unten geprueft
    if full != root and root not in full.parents:
        raise PfadVerboten()
    return full


def _lesen(p):
    full = _safe(p)
    if not full.is_file():
        raise FileNotFoundError()
    if full.stat().st_size > MAX_BYTES:
        raise ZuGross()
    return full


def _karte(pfad, roh):
    if (pfad is None) == (roh is None):
        raise EingabeFehler()                        # genau eines von beiden
    if pfad is not None:
        return cardparser.parse_eml(str(_lesen(pfad)))
    if len(roh.encode("utf-8", "replace")) > MAX_BYTES:
        raise ZuGross()
    msg = email.message_from_bytes(roh.encode("utf-8", "surrogateescape"), policy=policy.default)
    return cardparser.parse(**cardparser.eingabe(msg))


def _sicher(f):
    """Nur der Typname nach aussen, nie Meldung oder Stacktrace (koennten Mailinhalt enthalten)."""
    @functools.wraps(f)
    def w(*a, **k):
        try:
            return f(*a, **k)
        except Exception as e:
            return {"fehler": type(e).__name__}
    return w


_URL = re.compile(r"(https?://[^\s?#\"'<>]+)[?#][^\s\"'<>]*")
_MAILTO = re.compile(r"mailto:[^\s\"'<>]*", re.I)


def _urls_kuerzen(o):
    """Query und Fragment aus allen URLs, mailto raus (Empfaengeradresse, Tokens)."""
    if isinstance(o, str):
        return _MAILTO.sub("", _URL.sub(r"\g<1>", o))
    if isinstance(o, dict):
        return {k: _urls_kuerzen(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_urls_kuerzen(v) for v in o]
    return o


@mcp.tool()
@_sicher
def parse_email(pfad: str | None = None, roh: str | None = None) -> dict:
    """Mail (Pfad unterhalb MAILY_ROOT ODER Rohtext, genau eines) -> Karte.
    TRANSAKTION, Code oder persoenlich: nur {brand, type, conf, personal, code} (Alltag gehoert dem Geraet).
    Sonst volle Karte, URLs ohne Query/Fragment, ohne mailto und code_value."""
    c = _karte(pfad, roh)
    if c["type"] == "TRANSAKTION" or c["code"] or c["personal"]:
        return {k: c[k] for k in ("brand", "type", "conf", "personal", "code")}
    c.pop("code_value", None)
    return _urls_kuerzen(c)


@mcp.tool()
@_sicher
def classify(pfad: str | None = None, roh: str | None = None) -> dict:
    """Mail -> {typ, conf, personal, code (nur bool)}. Regelbasiert."""
    c = _karte(pfad, roh)
    return {"typ": c["type"], "conf": c["conf"], "personal": c["personal"], "code": c["code"]}


@mcp.tool()
@_sicher
def measure(ordner: str, labels: str) -> dict:
    """Zahlen wie parser/measure.py (nur Zahlen, keine Inhalte). ordner/labels relativ zu MAILY_ROOT."""
    folder, lab = _safe(ordner), _lesen(labels)
    if not folder.is_dir():
        raise NotADirectoryError()
    with open(lab, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    per, ok, feed, high, high_ok = defaultdict(lambda: [0, 0]), 0, 0, 0, 0
    code = {"treffer": 0, "false_positive": 0, "false_negative": 0}
    bulk = {"bulk": 0, "mit_abmeldeheader": 0, "mit_oneclick": 0, "mit_pixel": 0, "mit_fusszeilensatz": 0}
    yn = lambda v: (v or "").strip().lower().startswith("ja")
    for r in rows:
        c = cardparser.parse_eml(str(_lesen(os.path.relpath(folder / r["datei"], _root()))))
        t = r["typ"].strip().upper()
        if t not in TYPEN:
            raise EingabeFehler()
        hit = c["type"] == t
        per[t][0] += hit; per[t][1] += 1; ok += hit
        feed += (t == "TRANSAKTION") == (c["type"] == "TRANSAKTION")
        if c["conf"] == "high":
            high += 1; high_ok += hit
        lc = yn(r["code"])
        code["treffer"] += c["code"] == lc
        code["false_positive"] += c["code"] and not lc
        code["false_negative"] += (not c["code"]) and lc
        if c["type"] in ("WERBUNG", "INFORMATION"):
            s = c["signals"]
            bulk["bulk"] += 1
            bulk["mit_abmeldeheader"] += s["unsub_header"]["present"]
            bulk["mit_oneclick"] += s["unsub_header"]["one_click"]
            bulk["mit_pixel"] += s["tracking"]["pixel_present"]
            bulk["mit_fusszeilensatz"] += s["footer_sentence"] is not None
    n = len(rows)
    return {"n": n, "typ_genauigkeit": round(ok / n, 3) if n else None,
            "typ_je_klasse": {k: f"{v[0]}/{v[1]}" for k, v in per.items() if k in TYPEN},
            "feed_alltag_richtig": f"{feed}/{n}", "code": code,
            "konfidenz_high": f"{high}/{n}",
            "genauigkeit_nur_high": round(high_ok / high, 3) if high else None,
            "signale_haeufigkeit": bulk}


if __name__ == "__main__":
    mcp.run()
