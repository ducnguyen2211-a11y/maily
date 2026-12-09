"""Eval-Harness: misst eine Vorhersage (Regeln, später Klassifikator/Hybrid) auf einer festen Testhälfte.

Aufruf:  python -X utf8 -I ml/eval.py ORDNER LABELS.csv [ORDNER2 LABELS2 ...] [--json out.json] [--dev] [--split datei]
LABELS:  'datei,typ' (Komma, wie measure.py) oder 'id;typ' (Semikolon, id = Dateiname ohne .eml).
Split:   sha1(Absender-Domain) % 2 -> 0 = dev, 1 = test, damit Mails derselben Vorlage nicht in beiden Hälften liegen
         (sonst wirken an dev gestimmte Regeln auf test besser, als sie sind). --split datei: alter Split nach Dateiname.
         Berichtet wird nur test (--dev zeigt dev zusätzlich).
Ausgabe: nur Zahlen, nie Betreffs, Absender oder Dateinamen.
"""
import csv, email.parser, email.utils, hashlib, json, math, os, statistics, sys, time
from collections import Counter
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "parser"))
from cardparser import parse_eml

TYPEN = ("WERBUNG", "INFORMATION", "TRANSAKTION")
FEED = {"WERBUNG", "INFORMATION"}


def vorhersage(karte):
    """Austauschpunkt: Karte -> Typ. Heute die Regeln des Parsers."""
    return karte["type"]


def wilson(k, n, z=1.959964):
    """95-%-Wilson-Intervall für k Treffer aus n."""
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    h = z / d * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, m - h), min(1.0, m + h)


def haelfte(schluessel):
    return "test" if int(hashlib.sha1(schluessel.encode("utf-8")).hexdigest(), 16) % 2 else "dev"


def absender_domain(pfad):
    """Domain aus From, auf die letzten zwei Teile gekürzt (news.shop.de -> shop.de). None, wenn nicht lesbar."""
    # ponytail: letzte zwei Labels, bei co.uk & Co. fallen verschiedene Firmen zusammen; Public-Suffix-Liste, falls das stört
    try:
        with open(pfad, "rb") as f:
            h = email.parser.BytesHeaderParser().parse(f)
        adr = email.utils.parseaddr(str(h.get("From", "")))[1].lower()
    except Exception:
        return None
    dom = adr.rpartition("@")[2].strip(".>")
    return ".".join(dom.split(".")[-2:]) if "." in dom else None


def labels_lesen(pfad):
    with open(pfad, encoding="utf-8-sig") as f:
        text = f.read()
    if not text.strip():
        return []
    sep = ";" if ";" in text.splitlines()[0] else ","
    rows = list(csv.reader(text.splitlines(), delimiter=sep))
    kopf = [c.strip().lower() for c in rows[0]]
    if kopf[0] in ("datei", "id"):
        rows = rows[1:]
    i_typ = kopf.index("typ") if "typ" in kopf else 1
    out = []
    for r in rows:
        if not r or not r[0].strip():
            continue
        datei = r[0].strip()
        if not datei.lower().endswith(".eml"):
            datei += ".eml"
        out.append((datei, r[i_typ].strip().upper() if len(r) > i_typ else ""))
    return out


def laufen(paare, fn=vorhersage, split="absender"):
    """paare: [(ordner, labels_pfad)] -> Liste von Ergebnissen (ohne Dateinamen) + Fehlerzähler."""
    erg, fehler, ungueltig = [], Counter(), 0
    for ordner, lab in paare:
        for datei, typ in labels_lesen(lab):
            if typ not in TYPEN:
                ungueltig += 1
                continue
            schluessel = (absender_domain(os.path.join(ordner, datei)) or datei) if split == "absender" else datei
            t0 = time.perf_counter()
            try:
                karte = parse_eml(os.path.join(ordner, datei))
                pred = fn(karte)
            except Exception as e:
                fehler[(haelfte(schluessel), type(e).__name__)] += 1
                # Absturz zählt als falsch (bei Alltag als verpasst), sonst wäre die Quote geschönt
                erg.append({"h": haelfte(schluessel), "label": typ, "pred": None, "conf": "absturz",
                            "ms": (time.perf_counter() - t0) * 1000})
                continue
            erg.append({"h": haelfte(schluessel), "label": typ, "pred": pred, "conf": karte.get("conf"),
                        "ms": (time.perf_counter() - t0) * 1000})
    return erg, fehler, ungueltig


def kennzahlen(erg):
    n = len(erg)
    ok = sum(e["label"] == e["pred"] for e in erg)
    fa = sum(e["pred"] is not None and (e["label"] in FEED) == (e["pred"] in FEED) for e in erg)
    alltag = [e for e in erg if e["label"] == "TRANSAKTION"]
    a2f = sum(e["pred"] is None or e["pred"] in FEED for e in alltag)
    buckets = {}
    for e in erg:
        b = buckets.setdefault(str(e["conf"]), {"n": 0, "fehler": 0})
        b["n"] += 1
        b["fehler"] += e["label"] != e["pred"]
    ms = sorted(e["ms"] for e in erg)
    return {
        "n": n,
        "genauigkeit_3": {"k": ok, "wert": ok / n if n else None, "wilson95": wilson(ok, n)},
        "feed_alltag": {"k": fa, "wert": fa / n if n else None, "wilson95": wilson(fa, n)},
        # der schlimme Fehler: Alltag-Mail (Code, Beleg) landet im Feed
        "alltag_nach_feed": {"k": a2f, "von_alltag": len(alltag), "wert": a2f / len(alltag) if alltag else None,
                             "wilson95": wilson(a2f, len(alltag))},
        "konfusion": {l: {p: sum(e["label"] == l and e["pred"] == p for e in erg) for p in TYPEN} for l in TYPEN},
        "konfidenz": dict(sorted(buckets.items(), key=lambda kv: ("high", "mid", "low").index(kv[0]) if kv[0] in ("high", "mid", "low") else 9)),
        "ms_median": statistics.median(ms) if ms else None,
        "ms_p95": ms[min(len(ms) - 1, math.ceil(0.95 * len(ms)) - 1)] if ms else None,
    }


def bericht(erg, fehler, ungueltig, haelften=("test",), split="absender"):
    out = {"split": ("sha1(absender-domain) % 2" if split == "absender" else "sha1(dateiname) % 2") + ", 1 = test", "labels_ungueltig": ungueltig}
    for h in haelften:
        k = kennzahlen([e for e in erg if e["h"] == h])
        k["parser_fehler"] = {t: c for (hh, t), c in fehler.items() if hh == h}
        out[h] = k
    return out


def pct(x):
    return "–" if x is None else f"{x * 100:.1f} %"


def ci(w):
    return "–" if w is None else f"{w[0] * 100:.1f}–{w[1] * 100:.1f} %"


def markdown(out):
    z = []
    for h in ("test", "dev"):
        if h not in out:
            continue
        k = out[h]
        a = k["alltag_nach_feed"]
        z += [f"## {h} (n = {k['n']})", "", "| Kennzahl | Wert | 95 % Wilson |", "|---|---|---|",
              f"| Genauigkeit 3 Klassen | {k['genauigkeit_3']['k']}/{k['n']} = {pct(k['genauigkeit_3']['wert'])} | {ci(k['genauigkeit_3']['wilson95'])} |",
              f"| Feed/Alltag richtig | {k['feed_alltag']['k']}/{k['n']} = {pct(k['feed_alltag']['wert'])} | {ci(k['feed_alltag']['wilson95'])} |",
              f"| Alltag→Feed (verpasst) | {a['k']}/{a['von_alltag']} = {pct(a['wert'])} | {ci(a['wilson95'])} |",
              f"| Laufzeit/Mail | Median {k['ms_median'] or 0:.1f} ms, p95 {k['ms_p95'] or 0:.1f} ms | |",
              "", "| Label \\ Vorhersage | " + " | ".join(TYPEN) + " |", "|---|---|---|---|"]
        z += [f"| {l} | " + " | ".join(str(k["konfusion"][l][p]) for p in TYPEN) + " |" for l in TYPEN]
        z += ["", "| Konfidenz | n | Fehler |", "|---|---|---|"]
        z += [f"| {b} | {v['n']} | {v['fehler']} |" for b, v in k["konfidenz"].items()]
        pf = k["parser_fehler"]
        z += ["", f"Parser-Fehler: {sum(pf.values())}" + (" (" + ", ".join(f"{t}: {c}" for t, c in pf.items()) + ")" if pf else ""), ""]
    if out["labels_ungueltig"]:
        z.append(f"Labels ohne gültigen Typ übersprungen: {out['labels_ungueltig']}")
    return "\n".join(z)


def main(argv):
    args, js, dev, split = [], None, False, "absender"
    it = iter(argv)
    for a in it:
        if a == "--json":
            js = next(it, None)
        elif a == "--dev":
            dev = True
        elif a == "--split":
            split = next(it, "")
            if split not in ("absender", "datei"):
                sys.exit(__doc__)
        else:
            args.append(a)
    if not args or len(args) % 2 or (js is None and "--json" in argv):
        sys.exit(__doc__)
    erg, fehler, ungueltig = laufen(list(zip(args[::2], args[1::2])), split=split)
    out = bericht(erg, fehler, ungueltig, ("test", "dev") if dev else ("test",), split)
    print(markdown(out))
    if js:
        with open(js, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1:])
