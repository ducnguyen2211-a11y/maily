"""python -I parser/test_build_cards.py  -- prüft die Folge-ich-Zahlen aus Gmail-Labels."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_cards import brand_stats

mk = lambda b, d, u: {"brand": b, "date": d, "unread": u, "unsub": True, "signals": {"unsub_header": {"present": True}}}
s = brand_stats([mk("A", "2026-11-07T10:00:00", False), mk("A", "2026-11-20T10:00:00", True),
                 mk("B", "2026-11-25T10:00:00", True), mk("A", "2026-12-05T10:00:00", True),
                 mk("C", "2026-12-01T00:00:00", None)])
assert s["A"]["n"] == 3 and s["A"]["window_weeks"] == 4 and s["A"]["read_share"] == 0.33
assert s["A"]["weeks"] == [1, 1, 0, 1]          # neueste Mail zählt in die letzte Woche
assert "first" not in s["A"] and "first" in s["B"]   # "seit" nur, wenn klar im Fenster
assert "C" not in s                             # ohne Gmail-Labels keine Zahlen
print("ok")

# Markennamen aus dem Absender
from cardparser import brand_name
assert brand_name("Nina (Pingwatch)", "x@y.com") == "Pingwatch"
assert brand_name("Nordhafen Bank Client Services", "x@y.com") == "Nordhafen Bank"
assert brand_name("Studio Puls - Berlin", "x@y.com") == "Studio Puls"
assert brand_name("service@zahlfix.de", "service@zahlfix.de") == "Zahlfix"
assert brand_name("Sean from Lumen", "x@y.com") == "Lumen"
print("ok marken")

# Pflicht-Hinweise
from cardparser import NOTICE_RE
assert NOTICE_RE.search("Tax and Price Updates for Apps") and NOTICE_RE.search("Unsere AGB ändern sich")
assert not NOTICE_RE.search("Black Week: 15 % auf alles") and not NOTICE_RE.search("Neue Saison, neue Looks")
print("ok hinweise")

from build_cards import cache_hero
# verdächtige Bild-URLs werden gar nicht erst geladen (kein Netzaufruf: Rückgabe vor dem Abruf)
for u in ["https://click.shop.example/hero.jpg", "https://cdn.shop.example/h.jpg?utm_source=nl",
          "https://cdn.shop.example/h.jpg?uid=123", "https://cdn.shop.example/a%40b.example/h.jpg", "cid:x"]:
    assert cache_hero(u, "unused", "a@b.example") is None, u
print("ok hero")

from email.message import EmailMessage
from build_cards import mail_html
m = EmailMessage()
m.set_content("x")
m.add_alternative('<html><head><title>t</title></head><body style="background:url(https://t.example/b.png)">'
                  '<img src="https://t.example/p.gif"><img src="https://cdn.example/h.jpg?a=1&amp;b=2"></body></html>', subtype="html")
h = mail_html(m, {"https://cdn.example/h.jpg?a=1&b=2": "data:image/jpeg;base64,AA"})
assert "default-src 'none'" in h and h.index("Content-Security-Policy") < h.index("<title>")
assert ' src="https://' not in h and "url(https" not in h and 'src="data:image/jpeg;base64,AA"' in h
print("ok mail")

from cardparser import CTA_SKIP
for t in ["Instagram", "Bank Account ••••1234", "Mein Konto", "hier", "Se désinscrire", "A1B2C3-D4E5F6-0789AB", "a@b.example"]:
    assert CTA_SKIP.search(t), t
for t in ["Get 30% off", "Top 10 Deals", "Jetzt einladen", "SIGN UP", "Mehr erfahren", "Zu Ihren Dokumenten"]:
    assert not CTA_SKIP.search(t), t
print("ok cta")
