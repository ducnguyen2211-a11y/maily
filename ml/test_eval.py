"""python -X utf8 -I ml/test_eval.py  -- prüft Wilson, Split und einen Lauf auf den erfundenen Fixtures."""
import os, sys, tempfile
HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
from eval import wilson, haelfte, labels_lesen, laufen, bericht, markdown

FIX = os.path.join(os.path.dirname(HIER), "fixtures")
EML, LAB = os.path.join(FIX, "eml"), os.path.join(FIX, "labels.csv")

# Wilson gegen bekannte Werte
r = lambda w: tuple(round(x, 4) for x in w)
assert r(wilson(8, 10)) == (0.4902, 0.9433), wilson(8, 10)
assert r(wilson(0, 10)) == (0.0, 0.2775), wilson(0, 10)
assert r(wilson(10, 10)) == (0.7225, 1.0), wilson(10, 10)
assert wilson(0, 0) is None
print("ok wilson")

# Split deterministisch, unabhängig von Reihenfolge und Ordner
assert haelfte("03_transaktion_code.eml") == haelfte("03_transaktion_code.eml")
assert [haelfte(f"{i}.eml") for i in range(6)] == ["dev", "test", "test", "test", "dev", "test"]  # unabhängig per Python-hashlib nachgerechnet
print("ok split")

# Semikolon-Format id;typ ergibt dieselben Paare wie datei,typ
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "l.csv")
    with open(p, "w", encoding="utf-8") as f:
        f.write("id;typ\n" + "".join(f"{a[:-4]};{t}\n" for a, t in labels_lesen(LAB)) + "fehlt;WERBUNG\nx;QUATSCH\n")
    semi = labels_lesen(p)
    assert semi[:19] == labels_lesen(LAB) and len(semi) == 21
    erg, fehler, ungueltig = laufen([(EML, p)])
    assert ungueltig == 1 and sum(fehler.values()) == 1 and "FileNotFoundError" in str(fehler)
print("ok labels")

# Lauf auf den Fixtures (Mechaniktest, keine Qualitätsaussage)
erg, fehler, ungueltig = laufen([(EML, LAB)])
out = bericht(erg, fehler, ungueltig, ("test", "dev"))
t, d = out["test"], out["dev"]
assert (t["n"], d["n"]) == (8, 11) and not fehler and not ungueltig
assert t["genauigkeit_3"]["k"] == 8 and t["feed_alltag"]["k"] == 8
assert t["alltag_nach_feed"] == {"k": 0, "von_alltag": 4, "wert": 0.0, "wilson95": wilson(0, 4)}
assert t["konfusion"]["TRANSAKTION"]["TRANSAKTION"] == 4
assert {k: v["n"] for k, v in t["konfidenz"].items()} == {"high": 4, "mid": 3, "low": 1}
assert t["ms_median"] > 0 and t["ms_p95"] >= t["ms_median"]
md = markdown(out)
assert not any(a[:-4] in md for a, _ in labels_lesen(LAB)), "Dateinamen in der Ausgabe"
print("ok fixtures")

# austauschbare Vorhersage: alles Feed -> jede Alltag-Mail ist ein Alltag->Feed-Fehler
erg, fehler, _ = laufen([(EML, LAB)], fn=lambda karte: "INFORMATION")
t = bericht(erg, fehler, 0)["test"]
assert t["alltag_nach_feed"]["k"] == 4 and t["feed_alltag"]["k"] == 4 and t["konfidenz"]["high"]["fehler"] >= 1
print("ok vorhersage")

# Absturz zählt als falsch und bei Alltag als verpasst, nicht als ausgelassen
def kaputt(karte):
    raise ValueError
erg, fehler, _ = laufen([(EML, LAB)], fn=kaputt)
t = bericht(erg, fehler, 0)["test"]
assert t["n"] == 8 and t["feed_alltag"]["k"] == 0 and t["alltag_nach_feed"]["k"] == 4, t
assert t["parser_fehler"] == {"ValueError": 8}
print("ok absturz")
