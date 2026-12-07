"""Misst den Parser an einem Ordner mit .eml-Dateien gegen eine labels.csv.

Aufruf:  python3 -I measure.py ORDNER_MIT_EML labels.csv
labels.csv Spalten: datei,typ,hero,preheader,code[,pixel,einwilligung,fusszeile,oneclick]
  persoenlich: ja|nein (optional, leer = nicht gelabelt)
  pixel/fusszeile/oneclick: ja|nein    einwilligung: doi|welcome|keine   (die letzten vier Spalten sind optional)
  typ: WERBUNG|INFORMATION|TRANSAKTION
  hero/preheader/code: ja|nein   (Hero: 'unsicher' wird nur separat gezählt)
Schreibt results.json (nur Messwerte, keine Mailinhalte).
"""
import csv, json, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardparser import parse_eml


def yn(v):
    return (v or "").strip().lower().startswith("ja")


def main(folder, labels_csv):
    rows = list(csv.DictReader(open(labels_csv, encoding="utf-8")))
    res, per_type = [], defaultdict(lambda: [0, 0])
    hero_tp = hero_fp = hero_fn = hero_tn = 0
    pre_ok = pre_n = code_ok = code_fp = code_fn = 0
    sigstat = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "tn": 0})
    cover = defaultdict(int)
    pers = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for r in rows:
        card = parse_eml(os.path.join(folder, r["datei"]))
        ok_type = card["type"] == r["typ"].strip().upper()
        per_type[r["typ"].upper()][0] += ok_type
        per_type[r["typ"].upper()][1] += 1
        has_hero = card["hero"] is not None
        lab_hero, unsure = yn(r["hero"]), not r["hero"].strip() or "unsicher" in r["hero"].lower() or "gesch" in r["hero"].lower()
        if not unsure:
            hero_tp += has_hero and lab_hero
            hero_fp += has_hero and not lab_hero
            hero_fn += (not has_hero) and lab_hero
            hero_tn += (not has_hero) and not lab_hero
        if (r.get("preheader") or "").strip():      # leere Zelle = nicht gelabelt, nicht als "nein" zählen
            pre_ok += card["preheader"] == yn(r["preheader"]); pre_n += 1
        lab_code = yn(r["code"])
        code_ok += card["code"] == lab_code
        code_fp += card["code"] and not lab_code
        code_fn += (not card["code"]) and lab_code
        sig = card["signals"]
        if "pixel" in r:
            for key, found, lab in (("pixel", sig["tracking"]["pixel_present"], yn(r["pixel"])),
                                    ("fusszeile", sig["footer_sentence"] is not None, yn(r.get("fusszeile"))),
                                    ("oneclick", sig["unsub_header"]["one_click"], yn(r.get("oneclick"))),
                                    ("einwilligung", sig["consent_trace"] is not None, (r.get("einwilligung") or "keine").strip().lower() != "keine")):
                if not (r.get(key) or "").strip():
                    continue                         # nicht gelabelt
                c = sigstat[key]
                c["tp"] += found and lab; c["fp"] += found and not lab
                c["fn"] += (not found) and lab; c["tn"] += (not found) and not lab
        if (r.get("persoenlich") or "").strip():
            lab = yn(r["persoenlich"])
            pers["tp"] += card["personal"] and lab; pers["fp"] += card["personal"] and not lab
            pers["fn"] += (not card["personal"]) and lab; pers["tn"] += (not card["personal"]) and not lab
        bulk = r["typ"].strip().upper() in ("WERBUNG", "INFORMATION")   # Label, nicht Parser: die Zweifelsregel hängt selbst am Abmelde-Header
        cover["bulk"] += bulk
        cover["mit_abmeldeheader"] += bulk and sig["unsub_header"]["present"]
        cover["mit_oneclick"] += bulk and sig["unsub_header"]["one_click"]
        cover["mit_pixel"] += bulk and sig["tracking"]["pixel_present"]
        cover["mit_fusszeilensatz"] += bulk and sig["footer_sentence"] is not None
        cover["einwilligungsspur_in_mail"] += sig["consent_trace"] is not None
        cover["auth_alle_pass"] += bool(sig["auth"]["all_pass"])
        res.append({"datei": r["datei"], "typ_label": r["typ"], "typ_parser": card["type"], "conf": card["conf"],
                    "typ_ok": ok_type, "hero": has_hero, "hero_conf": (card["hero"] or {}).get("conf"),
                    "preheader": card["preheader"], "code": card["code"]})
    n = len(rows)
    high = [x for x in res if x["conf"] == "high"]
    summary = {
        "n": n,
        # zählt für den Nutzer: landet die Mail im richtigen Tab (Alltag = TRANSAKTION, sonst Feed)?
        "feed_alltag_richtig": f'{sum((x["typ_label"].strip().upper() == "TRANSAKTION") == (x["typ_parser"] == "TRANSAKTION") for x in res)}/{n}',
        "typ_genauigkeit": round(sum(x["typ_ok"] for x in res) / n, 3),
        "typ_je_klasse": {k: f"{v[0]}/{v[1]}" for k, v in per_type.items()},
        "hero": {"tp": hero_tp, "fp": hero_fp, "fn": hero_fn, "tn": hero_tn,
                 "precision": round(hero_tp / (hero_tp + hero_fp), 3) if hero_tp + hero_fp else None,
                 "recall": round(hero_tp / (hero_tp + hero_fn), 3) if hero_tp + hero_fn else None},
        "preheader_treffer": f"{pre_ok}/{pre_n}",
        "code": {"treffer": f"{code_ok}/{n}", "false_positive": code_fp, "false_negative": code_fn},
        "konfidenz_high": f"{len(high)}/{n}",
        "genauigkeit_nur_high": round(sum(x["typ_ok"] for x in high) / len(high), 3) if high else None,
        "an_ki_weiterreichen": n - len(high),
        **({"persoenlich": pers} if any(pers.values()) else {}),
        "signale_trefferqualitaet": {k: dict(v) for k, v in sigstat.items()},
        "signale_haeufigkeit_in_deinen_mails": {"hinweis": "gezählt unter den als WERBUNG/INFORMATION gelabelten Mails ('bulk')", **dict(cover)},
    }
    out = {"summary": summary, "mails": res}
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w"), indent=2, ensure_ascii=False)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("\nFehler:")
    for x in res:
        if not x["typ_ok"] or (x["hero"] and x["hero_conf"] is None):
            print(f"  {x['datei']}: Label {x['typ_label']} / Parser {x['typ_parser']} ({x['conf']})")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
