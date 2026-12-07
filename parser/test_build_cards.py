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
          "https://cdn.shop.example/h.jpg?uid=123", "https://cdn.shop.example/a%40b.example/h.jpg", "cid:x",
          "https://click.shop.example\\@cdn.ok.example/x.jpg", "https://cdn.ok.example/a b.jpg", " https://cdn.ok.example/x.jpg"]:
    assert cache_hero(u, "unused", "a@b.example") is None, u
print("ok hero")

from email.message import EmailMessage
from build_cards import mail_html, entschaerfen, SAFE_HEAD
m = EmailMessage()
m.set_content("x")
m.add_alternative('<html><head><title>t</title></head><body style="background:url(https://t.example/b.png)">'
                  '<img src="https://t.example/p.gif"><img src="https://cdn.example/h.jpg?a=1&amp;b=2"></body></html>', subtype="html")
h = mail_html(m, {"https://cdn.example/h.jpg?a=1&b=2": "data:image/jpeg;base64,AA"})
assert "default-src 'none'" in h and "<title>" not in h
assert 'src="https://' not in h and "url(" not in h and '<img src="data:image/jpeg;base64,AA">' in h and h.count("<img") == 2
print("ok mail")

# entschaerfen: Angriffsfälle (fixtures/golden/entschaerfen.json, auch vom TS-Port gelesen) gegen ein unabhängiges Orakel:
# die Ausgabe wird mit html.parser neu gelesen; nur erlaubte Elemente/Attribute, nichts darf eine Adresse laden.
import json, re
from html.parser import HTMLParser
ELEMENTE = {"html", "head", "body", "meta", "base", "style"} | __import__("build_cards").OK_TAGS
ESC = re.compile(r"\\([0-9a-fA-F]{1,6}) ?")


class Orakel(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_style = False

    def css(self, t):
        roh = t
        t = ESC.sub(lambda x: chr(int(x.group(1), 16)), t).lower()
        for u in re.finditer(r"url\s*\(", t):
            assert "\\" not in roh, roh                    # Escapes + url(: nie erlaubt, auch nicht für data:image/
            assert re.match(r"url\s*\(\s*[\"']?\s*data:image/", t[u.start():]), t
        assert not re.search(r"@import|image-set|image\(|src\(|cross-fade|element\(|expression|binding|behavior", t), t

    def handle_starttag(self, tag, attrs):
        assert tag in ELEMENTE, tag
        self.in_style = tag == "style"
        if tag == "meta":
            assert dict(attrs).get("http-equiv", "").lower() in ("content-security-policy", "x-dns-prefetch-control") \
                or dict(attrs).get("name") == "referrer" or dict(attrs) == {"charset": "utf-8"}, attrs
        for k, v in attrs:
            assert not k.startswith("on") and k not in ("srcset", "background", "poster", "action", "formaction", "ping", "data", "xlink:href"), k
            if k == "src":
                assert tag == "img" and v.lower().startswith("data:image/"), (tag, v)
            elif k == "href":
                assert tag == "a" and re.match(r"(https?:|mailto:|tel:|#)", v, re.I) and not re.search(r"[\t\n\r]", v), v
            elif k == "style":
                self.css(v)
            elif tag == "base":
                assert k == "target" and v == "_blank", attrs
            elif tag == "meta":
                pass
            else:
                assert k in __import__("build_cards").OK_ATTRS, k

    def handle_endtag(self, tag):
        self.in_style = False

    def handle_data(self, d):
        if self.in_style:
            self.css(d)


def orakel(out):
    o = Orakel()
    o.feed(out)
    o.close()
    assert out.startswith("<html><head>" + SAFE_HEAD + "</head><body"), out[:80]
    assert out.count("Content-Security-Policy") == 1 and out.lower().count("refresh") == 0, out


with open("fixtures/golden/entschaerfen.json", encoding="utf-8") as f:
    FAELLE = json.load(f)
for fall in FAELLE:
    ausgabe = entschaerfen(fall["html"], fall.get("lokal"))
    assert ausgabe == fall["ausgabe"], fall["name"]
    orakel(ausgabe)
print("ok entschaerfen", len(FAELLE), "Angriffsfaelle")


def e(h, lokal=None):
    return entschaerfen(h, lokal)[len("<html><head>" + SAFE_HEAD + "</head><body"):-len("</body></html>")]


# Was bleiben muss (sonst wäre "alles löschen" auch sicher)
assert e('<p style="color:red">Tom &amp; Jerry &lt;b&gt;</p>') == '><p style="color:red">Tom &amp; Jerry &lt;b&gt;</p>'
assert e('<a href="https://shop.example/x?a=1&amp;b=2" target=_blank>Shop</a>') == '><a href="https://shop.example/x?a=1&amp;b=2">Shop</a>'
assert e('<img src="data:image/png;base64,AAAA" alt="x" width=10>') == '><img src="data:image/png;base64,AAAA" alt="x" width="10">'
assert e('<TABLE BGCOLOR="#EEE"><TR><TD ColSpan=2>x</TD></TR></TABLE>') == '><table bgcolor="#EEE"><tr><td colspan="2">x</td></tr></table>'
assert e('<style>/* c */p{color:red;background:url(data:image/png;base64,AA)}@media (max-width:600px){p{color:blue}}</style>') \
    == '><style> p{color:red;background:url(data:image/png;base64,AA)}@media (max-width:600px){p{color:blue}}</style>'
assert e('<body bgcolor="#111" background="https://t/a"><p>a</p>') == ' bgcolor="#111"><p>a</p>'
assert e('<p>a</p><svg><image href="https://t/a"/></svg><p>b</p>') == "><p>a</p><p>b</p>"
assert e('<noscript><p>x</p></noscript>') == "><p>x</p>"
assert e('<p>a < b</p>') == "><p>a &lt; b</p>"
import time
_t = time.time()
entschaerfen("<!--x-->" * 131072 + "<p>x</p>")
assert time.time() - _t < 1, "Kommentare quadratisch"
print("ok bleibt")

from cardparser import CTA_SKIP
for t in ["Instagram", "Bank Account ••••1234", "Mein Konto", "hier", "Se désinscrire", "A1B2C3-D4E5F6-0789AB", "a@b.example"]:
    assert CTA_SKIP.search(t), t
for t in ["Get 30% off", "Top 10 Deals", "Jetzt einladen", "SIGN UP", "Mehr erfahren", "Zu Ihren Dokumenten"]:
    assert not CTA_SKIP.search(t), t
# Empfänger = Adresse, nicht Anzeigename: mit Name "Duc" fiele "Products" (enthält "duc") sonst als CTA weg
from cardparser import parse
c = parse('<a href="https://shop.example/p" style="background:#000;padding:12px">Products ansehen</a>', "", "Neu", "n@shop.example",
          headers={"To": "Duc <duc@mail.example>"})
assert c["cta"] and c["cta"]["text"] == "Products ansehen", c["cta"]
print("ok cta")

from cardparser import PERSONAL_RE, OWN_REPORT_RE, NEWSY_RE, TXN_RE, NOTICE_RE
for t in ["Client access to your Cloud Firestore database", "Das in deinem Shop-Account hinterlegte Alter", "Votre bulletin de prime",
          "There's an issue with your Demo (iOS) submission", "Your membership expires"]:
    assert PERSONAL_RE.search(t), t
assert OWN_REPORT_RE.search("Weekly uptime report - November") and not OWN_REPORT_RE.search("Activity report: what happened in AI")
assert TXN_RE.search("Die Beitragsrechnung Ihrer Haftpflicht") and TXN_RE.search("Réinitialisation de votre mot de passe")
assert NOTICE_RE.search("Updates to Shop’s Policies") and NOTICE_RE.search("Privacy policy update")
# Gegenlesen: diese Werbe-/Newsletter-Betreffe dürfen nicht als persönlich gelten
for t in ["Your app of the week: Notion", "Your options for spring: new collection", "Ihre Versicherung zum Bestpreis",
          "Your contract with the future: webinar", "Neue Saison, neue Looks", "Ihr Vorteil: 20 % auf alles"]:
    assert not PERSONAL_RE.search(t) or NEWSY_RE.search(t), t
for t in ["Hochrechnung: So wird 2027", "Berechnung deiner Rente - Webinar", "Rechnungswesen Webinar"]:
    assert not TXN_RE.search(t), t
for t in ["Our best return policy yet: free returns", "Insurance policies: 5 myths", "Richtlinie zur Nachhaltigkeit"]:
    assert not NOTICE_RE.search(t), t
print("ok persoenlich")

from signals import auth_results
g = "mx.google.com; dkim=pass header.i=@news.shop.example header.s=s1; spf=pass smtp.mailfrom=shop.example; dmarc=pass header.from=shop.example"
assert auth_results({"Authentication-Results": g, "From": "Shop <hi@shop.example>"})["all_pass"]
fremd = g.replace("@news.shop.example", "@evil.example")
assert auth_results({"Authentication-Results": fremd, "From": "hi@shop.example"})["dkim"] == "fremd"
assert auth_results({"Authentication-Results": "evil.example; dkim=pass header.i=@shop.example", "From": "hi@shop.example"})["dkim"] is None
from email.message import EmailMessage as _EM
m = _EM(); m.add_alternative('<html><header>x</header><img src="https://t.example/p.gif"></html>', subtype="html")
h = mail_html(m)
assert h.startswith("<html><head><meta charset=\"utf-8\"><meta http-equiv=\"Content-Security-Policy\"") and h.index("</head>") < h.index("<header>"), h[:80]   # kein <head>: CSP in echtem <head>, vor <header>
print("ok auth+head")

from cardparser import plattform_treffer, PLATFORMS, URL_IN_TEXT_RE, BRACKET_RE, clean
import time
for snd in ["x.com", "mail.x.com", "X <info@x.com>", "noreply@github.com"]:
    assert any(plattform_treffer(p, snd) for p in PLATFORMS), snd
for snd in ["info@netflix.com", "Netflix <info@netflix.com>", "a@dropbox.com", "a@fedex.com", "a@x.com.evil.example"]:
    assert not any(plattform_treffer(p, snd) for p in PLATFORMS), snd
assert clean(URL_IN_TEXT_RE.sub(" ", "a (https://x.example/p) b  http://y.example c")) == "a b c"
assert "http" not in URL_IN_TEXT_RE.sub(" ", "Mehr (https://a.example/x)\n\nhttps://b.example/y Weiter")   # 2. URL direkt nach URL-Klammer + Leerzeilen
assert BRACKET_RE.sub("|", "a [img] b [x y] c") == "a | b | c"
for pat, s in [(URL_IN_TEXT_RE, " " * 200000), (BRACKET_RE, "[" * 200000)]:
    t0 = time.perf_counter(); pat.sub(" ", s); dt = time.perf_counter() - t0
    assert dt < 0.05, (pat.pattern, dt)
print("ok plattform+muster")

# AP 2b: persönliche Mail
from cardparser import parse_eml, FREEMAIL_RE
_fx = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "eml")
assert parse_eml(os.path.join(_fx, "18_persoenlich.eml"))["personal"] is True
assert parse_eml(os.path.join(_fx, "19_freemail_newsletter.eml"))["personal"] is False      # List-Unsubscribe
assert parse_eml(os.path.join(_fx, "03_transaktion_code.eml"))["personal"] is False         # kein Freemail
_h = {"Message-ID": "<abc@mail.gmail.com>"}
assert parse("", "Dein Anmeldecode: 739204. Er läuft in 15 Minuten ab.", "Dein Code", "freund@gmail.com", headers=_h)["personal"] is False   # Code
assert parse("", "Hallo, bis Samstag", "Re: Samstag", "freund@gmail.com", headers=_h)["personal"] is True
assert parse("", "Hallo", "Re: Samstag", "freund@gmail.com", headers={"Message-ID": "<abc@evil.example>"})["personal"] is False   # fremde Message-ID
assert parse("", "Hallo", "Re: Samstag", "freund@gmail.com", headers={})["personal"] is False                                        # ohne Message-ID
assert parse("", "Hallo", "Re", "freund@gmail.com", headers={**_h, "Auto-Submitted": "auto-replied"})["personal"] is False
assert FREEMAIL_RE.match("gmail.com") and not FREEMAIL_RE.match("gmail.com.evil.example")
print("ok personal")

# Zweifelsregel: niedrige Konfidenz ohne List-Unsubscribe-Header -> Alltag (TRANSAKTION), conf bleibt low
_z = '<p>Unser Herbst-Sortiment mit 10 % Rabatt ist da.</p><a href="https://shop.example/u">Abmelden</a>'
_a = parse(_z, "", "Neu im Shop", "news@shop.example", headers={})
_b = parse(_z, "", "Neu im Shop", "news@shop.example", headers={"List-Unsubscribe": "<https://shop.example/u>"})
assert (_a["type"], _a["conf"]) == ("TRANSAKTION", "low"), (_a["type"], _a["conf"])
assert (_b["type"], _b["conf"]) == ("WERBUNG", "low"), (_b["type"], _b["conf"])
assert parse(_z, "", "Neu im Shop", "news@shop.example", headers={"List-Unsubscribe": "  "})["type"] == "TRANSAKTION"
print("ok zweifel")
