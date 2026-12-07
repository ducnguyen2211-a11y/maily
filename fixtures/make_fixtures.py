"""Erzeugt kleine, selbst erfundene Test-Mails (.eml) + labels.csv.
Sie bilden nur typische Strukturen nach (Preheader, Hero-Bild, Button, Code, Footer).
Sie testen die Mechanik, NICHT die Qualität an echten Mails."""
import os
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eml")
os.makedirs(OUT, exist_ok=True)

PRE = '<div style="display:none;max-height:0;overflow:hidden;mso-hide:all">{}</div>'
PIXEL = '<img src="https://track.mailer.example/o.gif?id=abc" width="1" height="1" alt="">'
FOOT = '<table><tr><td style="font-size:12px"><a href="https://x.example/unsub">Unsubscribe</a> · Musterstraße 1</td></tr></table>' + PIXEL


def eml(name, sender, subject, html, text, headers=None, charset="utf-8", cte=None, raw=b"", hook=None):
    """html/text None = Teil fehlt. headers: dict oder Liste von Paaren (für doppelte Namen, Reihenfolge bleibt).
    raw: fertige Kopfzeilen (Bytes) vor allen anderen, z. B. Encoded-Words in Latin-1; dann sender/subject = None.
    hook(m): baut die Struktur weiter um (related, Anhang)."""
    m = EmailMessage()
    if sender:
        m["From"] = sender
    m["To"] = "test@example.com"
    m["Date"] = format_datetime(datetime(2026, 12, 7, 9, tzinfo=timezone.utc) - timedelta(hours=9 * int(name[:2])))   # feste Daten für Demo-Karten
    if subject:
        m["Subject"] = subject
    for k, v in (headers.items() if isinstance(headers, dict) else headers or ()):
        m[k] = v
    kw = {"charset": charset, "cte": cte}
    if text is not None:
        m.set_content(text, **kw)
    if html is not None:
        (m.add_alternative if text is not None else m.set_content)(html, subtype="html", **kw)
    if hook:
        hook(m)
    for i, part in enumerate(m.walk()):       # feste Grenzen: erneutes Erzeugen ändert die Dateien nicht
        if part.is_multipart():
            part.set_boundary(f"=_{name[:2]}_{i}")
    open(os.path.join(OUT, name), "wb").write(raw + bytes(m))


# 1 Werbung ohne Hero: Logo-Leiste, Rabatt, Ablauf, Button mit Hintergrund
eml("01_werbung_ohne_hero.eml", "Demo Monitor <info@mail.demo-monitor.example>", "Cyber Monday is here. Your offer ends tomorrow.",
    PRE.format("Get set up with 30% off before Tuesday night.") +
    '<table><tr><td><img alt="DemoMonitor" src="https://x.example/logo.png" width="130"></td></tr>'
    '<tr><td style="font-size:46px;color:#fff;background:#111821">Three checks before <span style="color:#3bd671">Black Friday.</span></td></tr>'
    '<tr><td style="padding:10px 24px;background-color:#3bd671;border-radius:32px"><a href="https://x.example/c" style="color:#131b25;display:inline-block">Claim 30% off before December 1</a></td></tr>'
    '<tr><td>Your 30% off runs until Tuesday, December 1, 11:59 PM CET. Move your most important monitors to 60 second checks.</td></tr>'
    '<tr><td style="font-size:11px">You are receiving this email because you signed up at demo-monitor.example on 3 Nov 2025.</td></tr></table>' + FOOT,
    "Hi,\n\nYour 30% off runs until Tuesday, December 1, 11:59 PM CET. Move your most important monitors to 60 second checks.\n\nYou are receiving this email because you signed up at demo-monitor.example on 3 Nov 2025.\n\nUnsubscribe: https://x.example/unsub",
    headers={"List-Unsubscribe": "<https://x.example/unsub?u=1>, <mailto:unsub@demo-monitor.example>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
             "Authentication-Results": "mx.example; spf=pass; dkim=pass; dmarc=pass"})

# 2 Information mit Hero (100 %-Bild unter Logo)
eml("02_info_mit_hero.eml", "Beat Hall <no-reply@mailing.beathall.example>", "Neues Set aus Tokio ist online",
    PRE.format("Jetzt ansehen") +
    '<div><img src="https://x.example/beathall-logo.png" alt="beathall logo" style="width:auto;height:140px"></div>'
    '<a href="https://x.example/v"><img src="https://x.example/hero.gif" alt="Image Block" style="width:auto;max-width:100%;display:block"></a>'
    '<h3 style="color:#00ffff">Ein Set, das nach 2026 klingt, nach über 30 Jahren im Geschäft.</h3>'
    '<p>Der Produzent war dieses Jahr bei uns in Tokio, mit fast nur eigenen Edits und Mashups. Das komplette Set ist ab jetzt in voller Länge verfügbar. Eine Stunde, von Techno bis Rave, mit vielen Überraschungen.</p>'
    '<table><tr><td style="background-color:#ff00ff;padding:12px 40px"><a href="https://x.example/w" style="display:inline-block;color:#000">WATCH</a></td></tr></table>' + FOOT,
    "Ein Set, das nach 2026 klingt.\n\nDer Produzent war dieses Jahr bei uns in Tokio, mit fast nur eigenen Edits und Mashups. Das komplette Set ist ab jetzt verfügbar.\n\nAbmelden: https://x.example/unsub")

# 3 Transaktion: Verifizierungscode, kein Abmelde-Link, kein Preheader
eml("03_transaktion_code.eml", "Beispiel Login <noreply@auth.beispiel.example>", "Dein Bestätigungscode",
    '<table><tr><td>Hallo,</td></tr><tr><td>Dein Bestätigungscode lautet <b>482913</b>. Er ist 10 Minuten gültig.</td></tr>'
    '<tr><td>Wenn du das nicht warst, ignoriere diese Mail.</td></tr></table>',
    "Hallo,\n\nDein Bestätigungscode lautet 482913. Er ist 10 Minuten gültig.")

# 4 Benachrichtigung (Plattform)
eml("04_benachrichtigung.eml", "LinkedIn <notifications@em.linkedin.example>", "Anna commented on your post",
    PRE.format("See what Anna said") +
    '<table><tr><td><img src="https://x.example/li-logo.png" alt="LinkedIn" width="120"></td></tr>'
    '<tr><td>Anna commented on your post. Reply to join the conversation.</td></tr>'
    '<tr><td style="background-color:#0a66c2;padding:8px 20px;border-radius:20px"><a href="https://x.example/r" style="color:#fff">View comment</a></td></tr></table>' + FOOT,
    "Anna commented on your post. Reply to join the conversation.\n\nUnsubscribe: https://x.example/unsub")

# 5 Werbung mit Rabattcode (darf NICHT als Verifizierungscode zählen) + Produktbild
eml("05_werbung_rabattcode.eml", "Beispiel-Shop <hello@shop.example>", "Winter-Sale: 20 % auf alles",
    PRE.format("Nur noch zwei Tage, sichere dir deinen Rabatt") +
    '<img src="https://x.example/banner.jpg" alt="Winter Sale" width="600" height="300">'
    '<p>Nutze den Code WINTER20 für 20 % Rabatt auf alles. Gültig bis 7. Dezember.</p>'
    '<table><tr><td style="background-color:#fb923c;padding:12px 30px;border-radius:8px"><a href="https://x.example/s" style="color:#fff">Zum Shop</a></td></tr></table>' + FOOT,
    "Nutze den Code WINTER20 für 20 % Rabatt auf alles. Gültig bis 7. Dezember.\n\nAbmelden: https://x.example/unsub")

# 6 Transaktion: Bestellbestätigung mit Produktbildern und Abmelde-Link im Footer
eml("06_transaktion_bestellung.eml", "Beispiel-Shop <orders@shop.example>", "Deine Bestellung ist unterwegs",
    '<table><tr><td>Deine Bestellung 48213 wurde versendet.</td></tr><tr><td>Voraussichtliche Lieferung: Mittwoch.</td></tr></table>'
    '<img src="https://x.example/p1.jpg" width="120" height="120">' + FOOT,
    "Deine Bestellung 48213 wurde versendet. Voraussichtliche Lieferung: Mittwoch.\n\nAbmelden: https://x.example/unsub")

# 7 Bestätigungsanfrage (Double-Opt-in), kein Pixel, kein Abmelde-Link
eml("07_doi_bestaetigung.eml", "Maison Lumen <hello@maisonlumen.example>", "Bitte bestätige deine Anmeldung",
    '<table><tr><td>Hallo, fast geschafft. Bitte bestätige deine E-Mail-Adresse, damit wir dir den Newsletter schicken dürfen.</td></tr>'
    '<tr><td style="background-color:#8a2d3b;padding:12px 30px"><a href="https://maisonlumen.example/confirm?t=1" style="color:#fff">Anmeldung bestätigen</a></td></tr></table>',
    "Hallo, fast geschafft. Bitte bestätige deine E-Mail-Adresse.\n\nhttps://maisonlumen.example/confirm?t=1")

# 8 Willkommens-Mail mit deutschem Fußzeilen-Satz, Pixel, kein One-Click-Header (nur http)
eml("08_willkommen_fusszeile.eml", "Maison Lumen <hello@maisonlumen.example>", "Willkommen bei Maison Lumen",
    PRE.format("Schön, dass du dabei bist") +
    '<img src="https://maisonlumen.example/hero.jpg" alt="Kollektion" width="600" height="300">'
    '<h2>Willkommen in unserer Welt aus Licht</h2><p>Ab jetzt bekommst du Neuheiten und Geschichten aus unserer Werkstatt. Wir freuen uns, dass du dabei bist und zeigen dir, wie unsere Leuchten entstehen.</p>'
    '<table><tr><td style="background-color:#8a2d3b;padding:12px 30px"><a href="https://click.maisonlumen.example/r?u=1&utm_source=nl" style="color:#fff">Zur Kollektion</a></td></tr></table>'
    '<p style="font-size:11px">Du erhältst diese E-Mail, weil du dich am 3.11.2025 auf maisonlumen.example für unseren Newsletter angemeldet hast.</p>' + FOOT,
    "Willkommen in unserer Welt aus Licht. Du erhältst diese E-Mail, weil du dich am 3.11.2025 auf maisonlumen.example für unseren Newsletter angemeldet hast.\n\nAbmelden: https://x.example/unsub",
    headers={"List-Unsubscribe": "<https://maisonlumen.example/unsub?u=1>", "Authentication-Results": "mx.example; spf=pass; dkim=pass; dmarc=fail"})

# --- Mechanik-Fälle für den TS-Port (AP 2). Sie prüfen Zerlegung und Zeichen, keine Regelqualität. ---

# 9 Latin-1: Teile quoted-printable in ISO-8859-1, Betreff und Anzeigename als Latin-1-Encoded-Words
eml("09_latin1_umlaute.eml", None, None,
    '<table><tr><td><h2>Grüße aus der Mühle</h2><p>Unser neues Roggenbrot mit Kümmel ist ab Donnerstag in allen Filialen. '
    'Dazu gibt es Geschichten über Öfen, Mehl und Geduld, die wir in diesem Winter gesammelt haben.</p></td></tr>'
    '<tr><td style="font-size:11px">Sie erhalten diesen Newsletter, weil Sie sich auf kroeger-muehle.example angemeldet haben.</td></tr></table>' + FOOT,
    "Grüße aus der Mühle\n\nUnser neues Roggenbrot mit Kümmel ist ab Donnerstag in allen Filialen. Dazu gibt es Geschichten "
    "über Öfen, Mehl und Geduld, die wir in diesem Winter gesammelt haben.\n\nSie erhalten diesen Newsletter, weil Sie sich "
    "auf kroeger-muehle.example angemeldet haben.\n\nAbmelden: https://x.example/unsub",
    headers={"List-Unsubscribe": "<https://kroeger-muehle.example/abmelden?u=9>"}, charset="iso-8859-1", cte="quoted-printable",
    raw=b"From: =?iso-8859-1?q?M=FChlenb=E4ckerei_Kr=F6ger?= <news@kroeger-muehle.example>\n"
        b"Subject: =?iso-8859-1?q?Neues_aus_der_M=FChle=3A_Roggenbrot_mit_K=FCmmel?=\n")

# 10 Windows-1252 (Euro, typografische Anführungszeichen, Halbgeviertstrich), 8bit; Betreff als Base64-Encoded-Word
eml("10_cp1252_euro.eml", "Kerzenwerk Nord <angebote@kerzenwerk.example>", None,
    PRE.format("„Advent“ – spare 15 € auf alle Bienenwachskerzen") +
    '<p>Nur bis 24.12.: Spare 15 € auf alle Bienenwachskerzen – handgezogen in Kiel.</p>'
    '<table><tr><td style="background-color:#b45309;padding:12px 30px;border-radius:6px"><a href="https://kerzenwerk.example/advent" style="color:#fff">Jetzt sparen</a></td></tr></table>' + FOOT,
    "„Advent“ – spare 15 € auf alle Bienenwachskerzen.\n\nNur bis 24.12.: Spare 15 € auf alle Bienenwachskerzen – handgezogen in Kiel.\n\nAbmelden: https://x.example/unsub",
    headers={"List-Unsubscribe": "<https://kerzenwerk.example/u?id=10>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"},
    charset="windows-1252", raw=b"Subject: =?windows-1252?b?QWR2ZW50OiAxNSCAIHNwYXJlbiCWIG51ciBiaXMgSGVpbGlnYWJlbmQ=?=\n")

# 11 multipart/mixed[ alternative[ plain, related[ html, Bild (cid-Hero) ] ], PDF-Anhang ]
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360f8cfc0f01f0005fe02fea7d6a4e30000000049454e44ae426082")


def related_mit_anhang(m):
    html_part = m.get_payload()[1]
    html_part.add_related(PNG, "image", "png", cid="<spielplan-hero@theater-kanal.example>", filename="hero.png")
    m.add_attachment(b"%PDF-1.4\n% erfunden\n", maintype="application", subtype="pdf", filename="spielplan-januar.pdf")


eml("11_related_anhang.eml", "Theater am Kanal <spielplan@theater-kanal.example>", "Der Spielplan für Januar ist da",
    PRE.format("Drei Premieren, ein Gastspiel und Lesungen am Sonntag") +
    '<img src="cid:spielplan-hero@theater-kanal.example" alt="Bühne" width="600" height="320">'
    '<p>Im Januar zeigen wir drei Premieren und ein Gastspiel aus Lyon. Sonntags lesen Ensemblemitglieder aus ihren Lieblingsbüchern. '
    'Den ganzen Spielplan findest du im Anhang.</p>'
    '<table><tr><td style="background-color:#1d4ed8;padding:12px 30px;border-radius:6px"><a href="https://theater-kanal.example/spielplan" style="color:#fff">Spielplan ansehen</a></td></tr></table>' + FOOT,
    "Im Januar zeigen wir drei Premieren und ein Gastspiel aus Lyon. Sonntags lesen Ensemblemitglieder aus ihren Lieblingsbüchern.\n\nAbmelden: https://x.example/unsub",
    headers={"List-Unsubscribe": "<https://theater-kanal.example/abmelden>"}, hook=related_mit_anhang)

# 12 kein <head>, aber ein <header> (die CSP muss trotzdem vorne stehen)
eml("12_ohne_head_mit_header.eml", "Radweg Magazin <redaktion@radweg-magazin.example>", "Winterreifen fürs Rad: was sie bringen",
    '<html><header><img src="https://radweg-magazin.example/logo.png" alt="Radweg Magazin Logo" width="160"></header><body>'
    '<h1>Winterreifen fürs Rad</h1><p>Spikes, Lamellen oder einfach weniger Luftdruck? Wir haben drei Wochen lang verglichen, '
    'was bei Eis und Matsch wirklich hilft, und mit einer Werkstatt aus Leipzig über Fehler beim Wechsel gesprochen.</p>' + FOOT + '</body></html>',
    "Spikes, Lamellen oder einfach weniger Luftdruck? Wir haben drei Wochen lang verglichen, was bei Eis und Matsch wirklich hilft.\n\nAbmelden: https://x.example/unsub",
    headers={"List-Unsubscribe": "<https://radweg-magazin.example/abmelden>"})

# 13 Emojis: im Betreff, vor dem Code (Fenster -60 Zeichen fällt mitten in Emojis), im Teaser über die 200er-Grenze
eml("13_emoji_code.eml", "Kiosk App <noreply@kiosk-app.example>", "🔐 Dein Anmeldecode für Kiosk 🎉",
    PRE.format("Dein Code ist da " + "🔐✨" * 120) +
    '<table><tr><td>' + "🎉" * 70 + ' Hallo! 👋</td></tr><tr><td>Dein Anmeldecode: <b>739204</b> ⏱️ Er läuft in 15 Minuten ab.</td></tr>'
    '<tr><td>Wenn du das nicht warst, ignoriere diese Mail. 🙏</td></tr></table>',
    "🎉" * 70 + " Hallo! 👋\n\nDein Anmeldecode: 739204 ⏱️ Er läuft in 15 Minuten ab.\n\nWenn du das nicht warst, ignoriere diese Mail. 🙏")

# 14 zwei Authentication-Results, beide "mx.google.com": oben der echte (fail), unten ein vom Absender mitgeschickter (pass);
#    dazu Abmelde-Header in Kleinschreibung
G_ECHT = "mx.google.com; dkim=fail header.i=@kassenbank.example header.s=k1; spf=pass smtp.mailfrom=kassenbank.example; dmarc=fail header.from=kassenbank.example"
G_FALSCH = "mx.google.com; dkim=pass header.i=@kassenbank.example header.s=k1; spf=pass smtp.mailfrom=kassenbank.example; dmarc=pass header.from=kassenbank.example"
eml("14_doppelte_auth_kleine_header.eml", "Kassenbank Magazin <magazin@kassenbank.example>", "Kassenbank Magazin: fünf Tipps für den Jahreswechsel",
    PRE.format("Was sich 2027 bei Freibeträgen und Fristen ändert") +
    '<h2>Fünf Tipps für den Jahreswechsel</h2><p>Freibeträge prüfen, Daueraufträge anpassen, Unterlagen sortieren: '
    'unsere Redaktion hat zusammengestellt, was vor dem 31. Dezember sinnvoll ist und was warten kann.</p>' + FOOT,
    "Freibeträge prüfen, Daueraufträge anpassen, Unterlagen sortieren: unsere Redaktion hat zusammengestellt, was vor dem 31. Dezember sinnvoll ist.\n\nAbmelden: https://x.example/unsub",
    headers=[("Authentication-Results", G_ECHT), ("list-unsubscribe", "<https://kassenbank.example/nl/abmelden?k=14>"),
             ("list-unsubscribe-post", "List-Unsubscribe=One-Click"), ("Authentication-Results", G_FALSCH)])

# 15 nur Klartext
eml("15_nur_klartext.eml", "Praxis Dr. Lindqvist <termine@praxis-lindqvist.example>", "Terminbestätigung 12.01.",
    None, "Guten Tag,\n\nIhr Termin am 12.01. um 9:30 Uhr ist bestätigt. Bitte bringen Sie Ihre Versichertenkarte mit.\n\nPraxis Dr. Lindqvist")

# 16 nur HTML
eml("16_nur_html.eml", "Gartenkontor <shop@gartenkontor.example>", "Saatgut-Sale: 25 % auf alle Tomatensorten",
    PRE.format("Nur bis Sonntag: 25 % auf Tomaten, Chili und Kräuter") +
    '<img src="https://gartenkontor.example/tomaten.jpg" alt="Tomaten" width="600" height="300">'
    '<p>Bis Sonntag 25 % auf alle Tomatensorten. Jetzt für die Anzucht im Februar bestellen.</p>'
    '<table><tr><td style="background-color:#15803d;padding:12px 30px;border-radius:6px"><a href="https://gartenkontor.example/sale" style="color:#fff">Zum Sale</a></td></tr></table>' + FOOT,
    None, headers={"List-Unsubscribe": "<https://gartenkontor.example/u>"})

# 17 kaputtes HTML: kein <html>/<body>, offene Tabellen, Attribute ohne Anführungszeichen, verirrtes </div>
eml("17_kaputtes_html.eml", "Hafenkino <programm@hafenkino.example>", "Neu im Programm: Nordische Filmtage",
    '<table><tr><td><img src=https://hafenkino.example/filmtage.jpg width=600 height=320 alt=Filmtage>'
    '<tr><td><h2>Nordische Filmtage</h2><p>Zwölf Filme aus Island, Norwegen und Finnland, viele davon zum ersten Mal in Deutschland. '
    'An zwei Abenden sind die Regisseurinnen zu Gast.</div><p>Karten gibt es ab Montag an der Kasse.'
    '<table><tr><td style="font-size:12px"><a href=https://x.example/unsub>Unsubscribe</a> · Musterstraße 1',
    "Zwölf Filme aus Island, Norwegen und Finnland, viele davon zum ersten Mal in Deutschland. An zwei Abenden sind die Regisseurinnen zu Gast.\n\nUnsubscribe: https://x.example/unsub",
    headers={"List-Unsubscribe": "<https://hafenkino.example/abmelden>"})

# 18 persönliche Mail: Freemail-Absender, Message-ID vom selben Anbieter, keine Listen-Merkmale (AP 2b)
eml("18_persoenlich.eml", "Jonas Berger <freund@gmail.com>", "Re: Samstag bei dir?",
    None, "Hi,\n\nSamstag passt bei mir, ich bringe Kuchen mit. Kommt Mara auch?\n\nBis dann\nJonas",
    headers={"Message-ID": "<CAJq7x3k9mPz1fA@mail.gmail.com>", "In-Reply-To": "<20261205.1@example.com>"})

# 19 Gegenfall: Freemail-Absender, aber Mini-Newsletter mit List-Unsubscribe -> nicht persönlich
eml("19_freemail_newsletter.eml", "Lena Vogel <lena.vogel.briefe@gmail.com>", "Lenas Wochenbrief: drei Fundstücke",
    '<p>Diese Woche: ein Podcast über Bienen, ein Rezept für Linsensuppe und ein Foto vom Hafen.</p>'
    '<table><tr><td style="font-size:12px"><a href="https://x.example/unsub">Abmelden</a></td></tr></table>',
    "Diese Woche: ein Podcast über Bienen, ein Rezept für Linsensuppe und ein Foto vom Hafen.\n\nAbmelden: https://x.example/unsub",
    headers={"Message-ID": "<CAJq7x3k9mPz1fB@mail.gmail.com>", "List-Unsubscribe": "<mailto:lena.vogel.briefe+unsub@gmail.com>"})

LABELS = """datei,typ,hero,preheader,code,pixel,einwilligung,fusszeile,oneclick,persoenlich
01_werbung_ohne_hero.eml,WERBUNG,nein,ja,nein,ja,keine,ja,ja,nein
02_info_mit_hero.eml,INFORMATION,ja,ja,nein,ja,keine,nein,nein,nein
03_transaktion_code.eml,TRANSAKTION,nein,nein,ja,nein,keine,nein,nein,nein
04_benachrichtigung.eml,TRANSAKTION,nein,ja,nein,ja,keine,nein,nein,nein
05_werbung_rabattcode.eml,WERBUNG,ja,ja,nein,ja,keine,nein,nein,nein
06_transaktion_bestellung.eml,TRANSAKTION,nein,nein,nein,ja,keine,nein,nein,nein
07_doi_bestaetigung.eml,TRANSAKTION,nein,nein,nein,nein,doi,nein,nein,nein
08_willkommen_fusszeile.eml,INFORMATION,ja,ja,nein,ja,welcome,ja,nein,nein
09_latin1_umlaute.eml,INFORMATION,nein,nein,nein,ja,keine,ja,nein,nein
10_cp1252_euro.eml,WERBUNG,nein,ja,nein,ja,keine,nein,ja,nein
11_related_anhang.eml,INFORMATION,ja,ja,nein,ja,keine,nein,nein,nein
12_ohne_head_mit_header.eml,INFORMATION,nein,nein,nein,ja,keine,nein,nein,nein
13_emoji_code.eml,TRANSAKTION,nein,ja,ja,nein,keine,nein,nein,nein
14_doppelte_auth_kleine_header.eml,INFORMATION,nein,ja,nein,ja,keine,nein,ja,nein
15_nur_klartext.eml,TRANSAKTION,nein,nein,nein,nein,keine,nein,nein,nein
16_nur_html.eml,WERBUNG,ja,ja,nein,ja,keine,nein,nein,nein
17_kaputtes_html.eml,INFORMATION,ja,nein,nein,nein,keine,nein,nein,nein
18_persoenlich.eml,TRANSAKTION,nein,nein,nein,nein,keine,nein,nein,ja
19_freemail_newsletter.eml,INFORMATION,nein,nein,nein,nein,keine,nein,nein,nein
"""
open(os.path.join(os.path.dirname(OUT), "labels.csv"), "w", encoding="utf-8").write(LABELS)
print("ok")
