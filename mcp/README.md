# MCP-Server (lokal, nur lesend)

Stellt den Regel-Parser als MCP-Tools über stdio bereit. Kein Netz, keine Schreibzugriffe.

## Installation und Start

    pip install -r mcp/requirements.txt          # mcp==1.30.0 (offizielles Python-SDK, FastMCP)
    python -I mcp/server.py                      # startet stdio-Server (läuft, bis der Client schließt)

Für Claude Code (vom Repo-Wurzelordner aus):

    claude mcp add maily -- python -I mcp/server.py
    claude mcp add maily -e MAILY_ROOT=/pfad/zu/ordner -- python -I mcp/server.py   # anderer Wurzelordner

## Tools

- `parse_email(pfad | roh)`: Genau eines der beiden Argumente. Garantie: Alltag-Mails (TRANSAKTION, Code, persönlich) liefern nur Klassifikation `{brand, type, conf, personal, code}`. Alle anderen liefern die Karte mit URLs ohne Parameter (kein Query, kein Fragment), ohne mailto und ohne Code-Wert.
  Grenze: Die Garantie hängt an der Typ-Erkennung. Hält der Parser eine Alltag-Mail für Feed (Messung #25 auf frischen echten Mails, Testhälfte, Split nach Absender: 25/68 = 37 % vor, 10/68 = 15 % nach der Zweifelsregel), kommt ihr Text mit. Tokens im URL-Pfad (statt Query) bleiben stehen. Den Server deshalb nicht auf echte Mail-Ordner richten, solange die Fehlerquote so hoch ist.
- `classify(pfad | roh)`: `{typ, conf, personal, code}`. `code` ist nur `true/false`. Nutzt die Regeln; ein Klassifikator (AP 16) kann später davor, fehlt er, gelten die Regeln.
- `measure(ordner, labels)`: Zahlen wie `parser/measure.py` (Typ-Genauigkeit, Feed/Alltag, Code, Konfidenz, Signalhäufigkeit). Nur Zahlen, keine Inhalte, schreibt keine `results.json`.

Fehler kommen als `{"fehler": "Typname"}`, nie mit Meldung oder Stacktrace.

## Sicherheitsgrenzen

- Pfade sind relativ zu `MAILY_ROOT` (Standard `fixtures/eml`). `..`, Symlinks und absolute Pfade werden aufgelöst und abgelehnt, wenn sie außerhalb liegen (`PfadVerboten`).
- Maximal 10 MB pro Datei oder Rohtext (`ZuGross`).
- Keine Netzzugriffe, keine Schreibzugriffe. Pixel und Links werden nie geladen.
- Echte Mails: `MAILY_ROOT` nur bewusst auf einen eigenen Ordner setzen. Die Tool-Ausgaben gehen an das Modell des Clients.

## Tests

    python -X utf8 -I mcp/test_server.py
