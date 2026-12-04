# HMU (Arbeitstitel)

HMU schlägt zwei Menschen ein Gespräch vor, wenn beide gerade Zeit haben. Wer allein frei ist, bleibt unsichtbar.

Dieses Repository enthält:

1. `relay/` – den heutigen Relay-Server (Python, Flask, gunicorn) mit Web-App (`relay/static/`). **Stand heute vergleicht der Relay „frei / nicht frei“ noch im Klartext.** Er weiß also, wer frei ist.
   Seit 26.11.2026 öffnet der Server ein Gespräch erst, wenn beide „Jetzt verbinden“ tippen (Handschlag, `POST /matches/<pair_id>/ready`). **Die Web-App in diesem Repository nutzt den Handschlag noch nicht:** sie öffnet den Gesprächsraum sofort (älterer Weg, den der Server weiter unterstützt).
   Das Gespräch selbst läuft nicht über den Relay: über einen eigenen LiveKit-Server, wenn einer eingerichtet ist (`livekit_token.py`), sonst über Jitsi (Standard `meet.ffmuc.net`, einstellbar mit `KS_ROOM_BASE`).
2. `spec/` – einen **Entwurf** des Protokolls „Marken und Attrappen“, mit dem der Relay künftig nur noch Treffer sieht, nicht mehr, wer allein frei ist. Der Entwurf ist nicht gebaut und nicht von einer Fachperson geprüft.

## Wie dieser Code entstanden ist (ehrlich)

Ich (Jakob Schmitt) habe Idee, Bedienkonzept und Datenschutz-Regeln entworfen und die Tests mit echten Menschen gemacht. Den Code habe ich mit KI-Werkzeugen (Claude) geschrieben. Den Kern lerne ich gerade systematisch zu lesen und zu prüfen; mein Ziel bis Februar 2027 ist, ihn selbst erklären zu können.

## Starten (Entwicklung)

```bash
cd relay
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
gunicorn -c gunicorn.conf.py wsgi:app
```

Geheimnisse kommen nie ins Repository: VAPID-Schlüssel, APNs-Schlüssel, LiveKit-Schlüssel und das Einladungs-Geheimnis werden über Umgebungsvariablen oder Dateien außerhalb des Repos gesetzt (siehe Kopf von `server.py`, `apns.py`, `livekit_token.py`).

## Lizenzen

| Teil | Lizenz |
|---|---|
| `relay/` (Server und Web-App) | AGPL-3.0-or-later |
| `spec/` (Protokoll-Text) | CC BY 4.0 |
| künftige Bibliotheken (Swift, Kotlin, JS) | Apache-2.0 |
| künftige native Apps | MPL-2.0 |

Die Lizenztexte liegen in `LICENSE` (AGPL-3.0, gilt für `relay/`) und `spec/LICENSE` (CC BY 4.0).

## Nicht in diesem Repository

Kommentare im Code verweisen auf Dokumente im privaten Projektordner: `_KONTEXT.md` (Leitplanken), `design/SPEC_Design.md` (Oberfläche) und eine Betriebsanleitung für den Server. Sie sind nicht veröffentlicht.
