"""Tests: python -X utf8 -I mcp/test_server.py  (Fixtures sind erfunden, das prueft nur die Mechanik)"""
import csv, os, sys, tempfile
from pathlib import Path
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "mcp"))
import server as s

with open(REPO / "fixtures/labels.csv", encoding="utf-8") as fh:
    labels = {r["datei"]: r for r in csv.DictReader(fh)}
assert len(labels) == 19
for f, r in labels.items():                                   # Typ 01-19 + Code nur als bool
    c = s.classify(pfad=f)
    assert c["typ"] == r["typ"], (f, c)
    assert set(c) == {"typ", "conf", "personal", "code"} and isinstance(c["code"], bool)
    assert "fehler" not in s.parse_email(pfad=f)

code_card = s.parse_email(pfad="03_transaktion_code.eml")     # Code-Wert nirgends
val = s.cardparser.parse_eml(str(REPO / "fixtures/eml/03_transaktion_code.eml"))["code_value"]
assert val and "code_value" not in code_card and val not in repr(code_card) and val not in repr(s.classify(pfad="03_transaktion_code.eml"))

raw = (REPO / "fixtures/eml/01_werbung_ohne_hero.eml").read_text(encoding="utf-8", errors="replace")
assert s.classify(roh=raw)["typ"] == "WERBUNG"
assert s.classify()["fehler"] == "EingabeFehler" and s.classify(pfad="a", roh="b")["fehler"] == "EingabeFehler"

# Ausbruch
for p in ("../labels.csv", "../../parser/cardparser.py", str(REPO / "parser/cardparser.py"), "", "x\0y"):
    assert s.classify(pfad=p)["fehler"] == "PfadVerboten", p
assert s.measure("..", "../labels.csv")["fehler"] == "PfadVerboten"

with tempfile.TemporaryDirectory() as d:
    d = Path(d); root = d / "root"; root.mkdir(); (d / "aussen.eml").write_text("Subject: x\n\nhi")
    os.environ["MAILY_ROOT"] = str(root)
    try:                                                      # Symlink (Datei) bzw. Junction (Ordner, Windows) nach aussen
        (root / "link.eml").symlink_to(d / "aussen.eml")
        assert s.classify(pfad="link.eml")["fehler"] == "PfadVerboten"
    except OSError:
        pass
    if os.name == "nt":
        import subprocess
        subprocess.run(["cmd", "/c", "mklink", "/J", str(root / "jn"), str(d)], check=True, capture_output=True)
    else:
        (root / "jn").symlink_to(d)
    assert s.classify(pfad="jn/aussen.eml") == {"fehler": "PfadVerboten"}
    (root / "kaputt.eml").write_bytes(b"\xff\xfe\x00\x00 not a mail \x00" * 10)   # kaputt: nie Stacktrace
    r = s.classify(pfad="kaputt.eml")
    assert set(r) == {"fehler"} or set(r) == {"typ", "conf", "personal", "code"}, r
    assert s.classify(pfad="gibtsnicht.eml") == {"fehler": "FileNotFoundError"}
    (root / "gross.eml").write_bytes(b"x" * (s.MAX_BYTES + 1))
    assert s.classify(pfad="gross.eml") == {"fehler": "ZuGross"}
    # Parser wirft: Fehlerobjekt ohne Meldung
    s.cardparser.parse_eml = lambda p: 1 / 0
    assert s.classify(pfad="kaputt.eml") == {"fehler": "ZeroDivisionError"}

    # synthetische Mails (nur im Test erzeugt)
    def mail(subj, body, extra=()):
        return chr(10).join(["From: Shop <info@shop.example>", "To: kim@example.org", f"Subject: {subj}", *extra, "Content-Type: text/html; charset=utf-8", "", body])
    r1 = s.parse_email(roh=mail("Dein Code 739 201", "<p>Dein Code 739 201 gilt 10 Minuten</p>"))
    r2 = s.parse_email(roh=mail("Passwort zuruecksetzen", '<a href="https://x.example/r?token=GEHEIM123">Zuruecksetzen</a>'))
    r3 = s.parse_email(roh=mail("Neu", "<p>Hallo</p>", ["List-Unsubscribe: <mailto:abmelden-kim@example.org>"]))
    r4 = s.parse_email(roh=mail("Sommerangebot 20 % auf alles", '<p>Nur heute 20 % Rabatt</p><a style="background-color:#ff0000;padding:10px;border-radius:4px" href="https://x.example/w?utm=a&uid=kim42#frag">JETZT SHOPPEN</a>'
                                '<img src="https://x.example/h.png?uid=kim42" width="600" height="300">', ["List-Unsubscribe: <mailto:abmelden-kim@example.org>"]))
    assert "739" not in repr(r1) and "GEHEIM123" not in repr(r2) and set(r1) == {"brand", "type", "conf", "personal", "code"}
    assert "abmelden-kim" not in repr(r3) and "abmelden-kim" not in repr(r4), (r3, r4)
    assert "fehler" not in r4 and "utm" not in repr(r4) and "uid" not in repr(r4) and "frag" not in repr(r4), r4
    assert r4["cta"]["href"] == "https://x.example/w", r4
os.environ["MAILY_ROOT"] = str(REPO / "fixtures")
import importlib; importlib.reload(s.cardparser)
m = s.measure("eml", "labels.csv")
assert m["n"] == 19 and m["typ_genauigkeit"] == 1.0 and "eml" not in repr(m), m
print("ok", m["typ_genauigkeit"], m["feed_alltag_richtig"])
