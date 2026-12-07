"""Erzeugt kleine, selbst erfundene Test-Mails (.eml) + labels.csv.
Sie bilden nur typische Strukturen nach (Preheader, Hero-Bild, Button, Code, Footer).
Sie testen die Mechanik, NICHT die Qualität an echten Mails."""
import os
from email.message import EmailMessage

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eml")
os.makedirs(OUT, exist_ok=True)

PRE = '<div style="display:none;max-height:0;overflow:hidden;mso-hide:all">{}</div>'
PIXEL = '<img src="https://track.mailer.example/o.gif?id=abc" width="1" height="1" alt="">'
FOOT = '<table><tr><td style="font-size:12px"><a href="https://x.example/unsub">Unsubscribe</a> · Musterstraße 1</td></tr></table>' + PIXEL


def eml(name, sender, subject, html, text, headers=None):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = sender, "test@example.com", subject
    for k, v in (headers or {}).items():
        m[k] = v
    m.set_content(text)
    m.add_alternative(html, subtype="html")
    open(os.path.join(OUT, name), "wb").write(bytes(m))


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

open(os.path.join(os.path.dirname(OUT), "labels.csv"), "w", encoding="utf-8").write(
    "datei,typ,hero,preheader,code,pixel,einwilligung,fusszeile,oneclick\n"
    "01_werbung_ohne_hero.eml,WERBUNG,nein,ja,nein,ja,keine,ja,ja\n"
    "02_info_mit_hero.eml,INFORMATION,ja,ja,nein,ja,keine,nein,nein\n"
    "03_transaktion_code.eml,TRANSAKTION,nein,nein,ja,nein,keine,nein,nein\n"
    "04_benachrichtigung.eml,INFORMATION,nein,ja,nein,ja,keine,nein,nein\n"
    "05_werbung_rabattcode.eml,WERBUNG,ja,ja,nein,ja,keine,nein,nein\n"
    "06_transaktion_bestellung.eml,TRANSAKTION,nein,nein,nein,ja,keine,nein,nein\n"
    "07_doi_bestaetigung.eml,TRANSAKTION,nein,nein,nein,nein,doi,nein,nein\n"
    "08_willkommen_fusszeile.eml,INFORMATION,ja,ja,nein,ja,welcome,ja,nein\n")
print("ok")
