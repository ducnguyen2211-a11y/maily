"""Tagesroutine: neue Mails holen, Karten bauen, Prototyp im Browser öffnen. Alles lokal, nur lesend.

    python -X utf8 -I parser/heute.py [TAGE]     # Standard: Mails der letzten 28 Tage

Läuft der Server schon (Fenster von gestern offen), wird nur neu gebaut; im Browser neu laden reicht.
Korrekturen ("Gehört in …") bleiben erhalten: sie liegen im Browser, gebunden an den Dateinamen der Mail.
"""
import functools, http.server, json, os, sys, webbrowser
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_cards, fetch_eml

OUT = Path(__file__).resolve().parent.parent / "mails_api"
URL = "http://127.0.0.1:8765/prototyp.html"


def main(days="28"):
    query = f"newer_than:{days}d -in:sent -from:noreply@email.apple.com"
    before = len(list(OUT.glob("*.eml")))
    # Gelesen/ungelesen ändert sich: mit zwei Suchen auffrischen statt einer Anfrage pro Mail
    gm = fetch_eml.service().users().messages()
    unread = set(fetch_eml.ids_for(gm, query + " is:unread"))
    meta_f = OUT / "labels_gmail.json"
    meta = json.loads(meta_f.read_text()) if meta_f.exists() else {}
    for mid in fetch_eml.ids_for(gm, query):
        if (OUT / f"{mid}.eml").exists():
            meta[mid] = [l for l in meta.get(mid, []) if l != "UNREAD"] + (["UNREAD"] if mid in unread else [])
    meta_f.write_text(json.dumps(meta, indent=1))
    fetch_eml.main(str(OUT), query)            # lädt nur Mails, die noch nicht im Ordner liegen
    print(len(list(OUT.glob("*.eml"))) - before, "neue Mails")
    build_cards.main(str(OUT))
    try:
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), functools.partial(Quiet, directory=str(OUT)))
    except OSError:
        print("Server läuft schon:", URL, "(neu laden)")
        return webbrowser.open(URL)
    print("Prototyp:", URL, " Beenden mit Strg+C")
    webbrowser.open(URL)
    srv.serve_forever()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)      # Meldungen sofort, auch ohne Terminal
    try:
        main(*sys.argv[1:])
    except KeyboardInterrupt:
        pass
