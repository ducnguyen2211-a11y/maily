"""Holt Mails aus dem eigenen Gmail-Konto als .eml (nur lesend, lokal, markiert nichts als gelesen).

    python -I parser/fetch_eml.py ZIELORDNER "newer_than:28d -in:sent"   # Gmail-Suche
    python -I parser/fetch_eml.py ZIELORDNER mails/ids.txt                # oder Datei mit IDs

Schreibt ZIELORDNER/<id>.eml und ZIELORDNER/labels_gmail.json ({id: [UNREAD, CATEGORY_PROMOTIONS, ...]}).
Braucht credentials.json (OAuth-Client "Desktop-App") im Projektordner.
Beim ersten Lauf öffnet sich der Browser zur Freigabe; das Token landet in token.json.
Beide Dateien sind in .gitignore. Bereits geholte Mails werden übersprungen.
"""
import base64
import json
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parent.parent
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def service():
    tok = ROOT / "token.json"
    creds = Credentials.from_authorized_user_file(tok, SCOPES) if tok.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    elif not creds or not creds.valid:
        creds = InstalledAppFlow.from_client_secrets_file(ROOT / "credentials.json", SCOPES).run_local_server(port=0)
    tok.write_text(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def ids_for(gm, source):
    p = Path(source)
    if p.is_file():
        return [l.split("#")[0].strip() for l in p.read_text().splitlines() if l.split("#")[0].strip()]
    ids, page = [], None
    while True:
        r = gm.list(userId="me", q=source, maxResults=500, pageToken=page).execute(num_retries=6)
        ids += [m["id"] for m in r.get("messages", [])]
        page = r.get("nextPageToken")
        if not page:
            return ids


def main(outdir, source):
    out = Path(outdir)
    out.mkdir(exist_ok=True)
    gm = service().users().messages()
    meta_f = out / "labels_gmail.json"
    meta = json.loads(meta_f.read_text()) if meta_f.exists() else {}
    try:
        fetch_all(gm, source, out, meta)
    finally:                                   # Labels auch bei Abbruch (Quota, Netz) behalten
        meta_f.write_text(json.dumps(meta, indent=1))


def fetch_all(gm, source, out, meta):
    # execute(num_retries) wartet bei Googles Minutenlimit (403/429 rateLimitExceeded) mit Backoff und versucht erneut
    for mid in ids_for(gm, source):
        if (out / f"{mid}.eml").exists():
            if mid not in meta:                                     # Labels nachholen, ohne Mail neu zu laden
                meta[mid] = gm.get(userId="me", id=mid, format="minimal").execute(num_retries=6).get("labelIds", [])
            continue
        m = gm.get(userId="me", id=mid, format="raw").execute(num_retries=6)   # format=raw ändert keine Labels
        (out / f"{mid}.eml").write_bytes(base64.urlsafe_b64decode(m["raw"]))
        meta[mid] = m.get("labelIds", [])
        print("ok", mid)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
