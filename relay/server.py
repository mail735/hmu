"""
HMU (Arbeitsname, früher „Kontext-Scheduler“) — Relay, Stand Handschlag 26.11.2026

Kleinster Server, den die Architektur-Leitplanken erlauben. Die Leitplanken
stehen in `_KONTEXT.md` §3 im privaten Projektordner, nicht in diesem
Repository; die Punkte unten fassen sie für den Server zusammen:

1. Intent-Registry: zwei MENSCHEN (nicht Geräte) koppeln sich über einen
   Einmal-Code. Jede Person hat genau einen Token (Tabelle `accounts`),
   egal wie viele Kontakte und Geräte.
2. Signal-Modell: ein Token bekommt Signale aus mehreren Quellen
   (Geste > Mac-Agent > Kurzbefehl/Fokus-Brücke > Cloud). Abgelaufenes
   Signal = „unbekannt“, nie „frei“ (Staleness-Regel).
3. Doppel-Blind: `/poll` liefert nur „wartet“ oder ein GEMEINSAMES Match,
   wenn beide Seiten mindestens STABILITY_WINDOW_SECONDS gleichzeitig frei
   waren. Kein Zustand einer Person erreicht je das Gerät der anderen
   (Design-Around Genesys US9934491B2). Pausieren eines Kontakts sieht die
   andere Seite ebenfalls nicht.
4. Weckruf nach dem Match: Web Push (PWA) und APNs (native App, nur wenn
   konfiguriert, relay/apns.py). Quelle der Wahrheit bleibt `/poll`.
5. Konto löschen (DSGVO Art. 17): `DELETE /account` entfernt alles zu
   diesem Token sofort. Testrückmeldungen (`/feedback`) liegen getrennt.

6. Handschlag (26.11.2026): Ein Treffer öffnet das Gespräch erst, wenn
   beide „Jetzt verbinden“ tippen (`POST /matches/<pair_id>/ready`, Wartezeit
   KS_READY_WAIT, Standard 3 Min). `/poll` liefert `room_url` weiter mit,
   damit ältere Clients ohne Handschlag sofort öffnen können.

Der Anruf selbst läuft nicht über diesen Server: mit LiveKit-Konfiguration
über den eigenen LiveKit-Server (`/rooms/<pair_id>/token`, livekit_token.py),
sonst über Jitsi (KS_ROOM_BASE, Standard meet.ffmuc.net). Keine Medien, keine Kalender-/Mail-Daten, keine App-Namen, kein
Ort erreichen den Server (M3: nur Ja/Nein + Zeitstempel je Signal).

Token-Übergabe (B2, 20.11.2026): bevorzugt im Header
`Authorization: Bearer <token>` (oder `X-KS-Token`). Body-Feld `token`
und `?token=` bleiben als Rückfall für den Mac-Agenten und die native
App v0.1 erhalten und werden im Log geschwärzt.

Start:
    Entwicklung:  python3 server.py                      (Flask-Dev-Server)
    Betrieb:      gunicorn -c gunicorn.conf.py wsgi:app   (Betriebsanleitung nicht im Repository)
"""

import contextlib
import json
import logging
import os
import random
import re
import secrets
import sqlite3
import string
import threading
import time
import uuid
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, redirect, request, send_from_directory

try:
    from pywebpush import WebPushException, webpush
except ImportError:  # pragma: no cover - nur vor `pip install -r requirements.txt`
    webpush = None
    WebPushException = Exception

import apns
import livekit_token

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

APP_NAME = os.environ.get("KS_APP_NAME", "HMU")
DB_PATH = os.environ.get("KS_DB_PATH", os.path.join(BASE_DIR, "relay.db"))
VAPID_PRIVATE_KEY_PATH = os.environ.get(
    "KS_VAPID_KEY_PATH", os.path.join(BASE_DIR, "vapid_private_key.pem")
)
VAPID_CONTACT = os.environ.get("KS_VAPID_CONTACT", "mailto:admin@example.org")

STABILITY_WINDOW_SECONDS = int(os.environ.get("KS_STABILITY_WINDOW", 5 * 60))
MATCH_TTL_SECONDS = int(os.environ.get("KS_MATCH_TTL", 10 * 60))
MATCH_COOLDOWN_SECONDS = int(os.environ.get("KS_MATCH_COOLDOWN", 30 * 60))
INVITE_TTL_SECONDS = int(os.environ.get("KS_INVITE_TTL", 7 * 24 * 60 * 60))  # 7 Tage (Jakob 25.11.2026, vorher 24 h)
MAX_SIGNAL_TTL_SECONDS = int(os.environ.get("KS_MAX_SIGNAL_TTL", 6 * 60 * 60))
# Handschlag (26.11.2026, Jakob): Ein Gespräch öffnet sich erst, wenn BEIDE
# „Jetzt verbinden“ getippt haben. Wer zuerst tippt, wartet so lange auf die
# andere Person; danach gilt sein Tipp als zurückgenommen (still, ohne Spur).
READY_WAIT_SECONDS = int(os.environ.get("KS_READY_WAIT", 3 * 60))
# Frei-Tipp mit frei gewählter Dauer (Tester-Feedback 23.11.2026): Ein
# „frei“ per Geste gilt 5 bis 240 Minuten. Zu kleine oder zu große Werte
# werden still auf die Grenze gesetzt, nicht abgelehnt, damit ältere Clients
# (iOS-App) weiter funktionieren. „Nicht frei“ (z. B. „Doch nicht“ = 60 s)
# und andere Quellen sind davon nicht betroffen.
GESTURE_FREE_MIN_SECONDS = int(os.environ.get("KS_MIN_FREE_TTL", 5 * 60))
GESTURE_FREE_MAX_SECONDS = int(os.environ.get("KS_MAX_FREE_TTL", 18 * 60 * 60))  # 18 h: Aufstehen bis Schlafen (Jakob 25.11.2026, vorher 4 h)
FEEDBACK_MAX_BYTES = int(os.environ.get("KS_FEEDBACK_MAX_BYTES", 16 * 1024))
# Kreise (20.11.2026, Jakob-Entscheid: bis 7 Personen). Ein Kreis ist intern
# eine Menge gewöhnlicher Paare (Spalte pairs.circle_id); der Treffer bleibt
# paarweise und doppelt-blind (R14, Auflagen K1–K4, A1–A4).
MAX_CIRCLE_MEMBERS = int(os.environ.get("KS_MAX_CIRCLE_MEMBERS", 7))
CIRCLE_INVITE_TTL_SECONDS = int(os.environ.get("KS_CIRCLE_INVITE_TTL", 7 * 24 * 60 * 60))
CIRCLE_KINDS = ("normal", "arbeiten")
MODES = ("reden", "arbeiten")
# Gesprächsraum: Jitsi-Instanz ohne Anmeldung (meet.jit.si verlangt eine,
# Solo-Test 24.10.2026; Freifunk München nicht).
ROOM_BASE = os.environ.get("KS_ROOM_BASE", "https://meet.ffmuc.net").rstrip("/")
# Gesetzt: Wer noch KEIN Konto hat, braucht für POST /invites den Header
# X-KS-Secret (öffentlicher Relay, Fremde sollen keine Konten anlegen).
# Wer schon einen Token hat, lädt ohne Geheimnis ein.
INVITE_SECRET = os.environ.get("KS_INVITE_SECRET") or None
if not INVITE_SECRET and os.environ.get("KS_INVITE_SECRET_FILE"):
    with open(os.environ["KS_INVITE_SECRET_FILE"]) as _f:
        INVITE_SECRET = _f.read().strip() or None

CONFIDENCE_TIER = {
    "gesture": 4,
    "mac_agent": 3,
    "focus_bridge": 2,
    "ios_shortcut": 2,
    "cloud": 1,
}

DEFAULT_TTL_SECONDS = {
    "gesture": int(os.environ.get("KS_TTL_GESTURE", 90 * 60)),
    "mac_agent": int(os.environ.get("KS_TTL_MAC_AGENT", 10 * 60)),
    "focus_bridge": int(os.environ.get("KS_TTL_FOCUS_BRIDGE", 8 * 60)),
    "ios_shortcut": int(os.environ.get("KS_TTL_IOS_SHORTCUT", 45 * 60)),
    "cloud": int(os.environ.get("KS_TTL_CLOUD", 20 * 60)),
}

WEBHOOK_SIGNALS = {
    "flow_start": "unavailable",
    "flow_end": "available",
    "interruptible": "available",
    "focus_on": "unavailable",
    "focus_off": "available",
}

PUSH_TEXTS = {
    "de": ("Ihr habt beide gerade Zeit", "Tippe, um zu verbinden. Oder lass es, dann passiert nichts."),
    "en": ("You're both free right now", "Tap to connect. Or don't, and nothing happens."),
    "fr": ("Vous êtes dispo tous les deux", "Touche pour vous connecter. Sinon, rien ne se passe."),
}

# Handschlag: an die Person, die noch nicht getippt hat (die andere wartet schon).
PUSH_TEXTS_WAITING = {
    "de": ("Die andere Person wartet schon", "Sie hat „Jetzt verbinden“ getippt. Tippe auch, dann geht das Gespräch auf."),
    "en": ("The other person is already waiting", "They tapped “Connect now”. Tap too and the call opens."),
    "fr": ("L'autre personne attend déjà", "Elle a touché « Se connecter ». Touche aussi et l'appel s'ouvre."),
}
# Handschlag: an die Person, die zuerst getippt hat (jetzt sind beide bereit).
PUSH_TEXTS_GO = {
    "de": ("Ihr seid beide bereit", "Tippe, um das Gespräch zu öffnen."),
    "en": ("You're both ready", "Tap to open the call."),
    "fr": ("Vous êtes prêts tous les deux", "Touche pour ouvrir l'appel."),
}

# Kreis „Arbeiten“: stilles Mitarbeiten, kein Thema, keine Sitzungslänge (A3).
PUSH_TEXTS_WORK = {
    "de": ("Arbeitet ihr zusammen?", "Ihr seid beide gerade frei zum Arbeiten. Tippe, um zu verbinden. Oder lass es."),
    "en": ("Work together?", "You're both free to work right now. Tap to connect. Or don't."),
    "fr": ("Vous travaillez ensemble ?", "Vous êtes dispo tous les deux pour travailler. Touche pour vous connecter. Ou pas."),
}

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
_lock = threading.Lock()


@contextlib.contextmanager
def _db():
    """Verbindung mit Commit/Rollback UND explizitem Schließen (20.11.2026):
    `with sqlite3.connect()` schließt nicht; offene Verbindungen blieben bis zur
    Garbage Collection liegen, unter Last lief der Worker in „Too many open
    files“ (launchd-Grenze 256)."""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def _add_column(conn, table, ddl):
    try:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")
    except sqlite3.OperationalError:
        pass


def _init_db():
    with _db() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS invites (
                code TEXT PRIMARY KEY,
                token_a TEXT NOT NULL,
                created_at REAL NOT NULL,
                consumed INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS pairs (
                pair_id TEXT PRIMARY KEY,
                token_a TEXT NOT NULL,
                token_b TEXT NOT NULL,
                created_at REAL NOT NULL,
                last_matched_at REAL
            );
            CREATE TABLE IF NOT EXISTS pending_matches (
                pair_id TEXT PRIMARY KEY,
                room_url TEXT NOT NULL,
                created_at REAL NOT NULL,
                delivered_a INTEGER NOT NULL DEFAULT 0,
                delivered_b INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS signals (
                token TEXT NOT NULL,
                source TEXT NOT NULL,
                state TEXT NOT NULL,
                ttl_seconds INTEGER NOT NULL,
                created_at REAL NOT NULL,
                note TEXT,
                PRIMARY KEY (token, source)
            );
            CREATE TABLE IF NOT EXISTS participant_status (
                token TEXT PRIMARY KEY,
                state TEXT NOT NULL,
                since REAL NOT NULL,
                updated_at REAL NOT NULL,
                source TEXT
            );
            CREATE TABLE IF NOT EXISTS push_subscriptions (
                token TEXT PRIMARY KEY,
                endpoint TEXT NOT NULL,
                p256dh TEXT NOT NULL,
                auth TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS accounts (
                token TEXT PRIMARY KEY,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS apns_devices (
                device_token TEXT PRIMARY KEY,
                token TEXT NOT NULL,
                environment TEXT NOT NULL,
                topic TEXT,
                lang TEXT,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at REAL NOT NULL,
                data TEXT NOT NULL
            );
            """
        )
        _add_column(conn, "push_subscriptions", "lang TEXT")
        # B2: Kontaktliste + Pausieren je Seite (die andere Seite sieht es nie).
        _add_column(conn, "pairs", "invite_code TEXT")
        # Einlader-Name liegt beim Code, nie im Link (Testbefund 25.11.2026: ?von= war fälschbar).
        _add_column(conn, "invites", "inviter_name TEXT")
        _add_column(conn, "pairs", "paused_a INTEGER NOT NULL DEFAULT 0")
        _add_column(conn, "pairs", "paused_b INTEGER NOT NULL DEFAULT 0")
        neu = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'push_endpoints'"
        ).fetchone() is None
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS push_endpoints (
                endpoint TEXT PRIMARY KEY,
                token TEXT NOT NULL,
                p256dh TEXT NOT NULL,
                auth TEXT NOT NULL,
                created_at REAL NOT NULL,
                lang TEXT
            )
            """
        )
        if neu:
            conn.execute(
                """
            INSERT OR IGNORE INTO push_endpoints (endpoint, token, p256dh, auth, created_at, lang)
            SELECT endpoint, token, p256dh, auth, created_at, lang FROM push_subscriptions
            """
            )
        # Kreise (20.11.2026), rein additiv: neue Tabellen + zwei neue Spalten.
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS circles (
                circle_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'normal',
                created_by TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS circle_members (
                circle_id TEXT NOT NULL,
                token TEXT NOT NULL,
                display_name TEXT,
                joined_at REAL NOT NULL,
                paused INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (circle_id, token)
            );
            CREATE TABLE IF NOT EXISTS circle_invites (
                code TEXT PRIMARY KEY,
                circle_id TEXT NOT NULL,
                created_by TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            """
        )
        _add_column(conn, "pairs", "circle_id TEXT")
        _add_column(conn, "signals", "mode TEXT")
        # Handschlag (26.11.2026): Zeitpunkt des „Jetzt verbinden“ je Seite und
        # wann beide bereit waren. Rein additiv.
        _add_column(conn, "pending_matches", "ready_a REAL")
        _add_column(conn, "pending_matches", "ready_b REAL")
        _add_column(conn, "pending_matches", "go_at REAL")
        # Bestehende Tokens einmalig als Konten übernehmen (vor B2 gab es
        # keine Kontentabelle; ein Token galt über pairs/invites).
        now = time.time()
        for col_sql in (
            "SELECT token_a AS t FROM invites",
            "SELECT token_a AS t FROM pairs",
            "SELECT token_b AS t FROM pairs",
        ):
            conn.execute(f"INSERT OR IGNORE INTO accounts (token, created_at) SELECT t, {now} FROM ({col_sql})")


# ---------------------------------------------------------------------------
# Hilfen
# ---------------------------------------------------------------------------


def _req_token(body=None):
    """Header zuerst (kein Token in Adresse oder Log), dann Body, dann Query."""
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    if request.headers.get("X-KS-Token"):
        return request.headers["X-KS-Token"].strip()
    if body and body.get("token"):
        return body["token"]
    return request.args.get("token")


def _gen_invite_code(n=6):
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(n))


def _token_known(conn, token):
    if not token:
        return False
    return conn.execute("SELECT 1 FROM accounts WHERE token = ?", (token,)).fetchone() is not None


def _new_account(conn):
    token = secrets.token_urlsafe(24)
    conn.execute("INSERT INTO accounts (token, created_at) VALUES (?, ?)", (token, time.time()))
    return token


def _pairs_for_token(conn, token):
    return conn.execute(
        "SELECT * FROM pairs WHERE token_a = ? OR token_b = ?", (token, token)
    ).fetchall()


def _upsert_signal(conn, token, source, state, ttl_seconds, note=None, mode=None):
    now = time.time()
    conn.execute(
        """
        INSERT INTO signals (token, source, state, ttl_seconds, created_at, note, mode)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(token, source) DO UPDATE SET
            state = excluded.state,
            ttl_seconds = excluded.ttl_seconds,
            created_at = excluded.created_at,
            note = excluded.note,
            mode = excluded.mode
        """,
        (token, source, state, ttl_seconds, now, note, mode),
    )


def _aggregate_state(conn, token, now):
    """Staleness-Regel: kein frisches Signal -> "unknown", NIE "available".
    Höchste Konfidenz-Stufe gewinnt, darin das jüngste Signal."""
    rows = conn.execute("SELECT * FROM signals WHERE token = ?", (token,)).fetchall()
    fresh = [r for r in rows if now - r["created_at"] <= r["ttl_seconds"]]
    if not fresh:
        return "unknown", None
    best_tier = max(CONFIDENCE_TIER.get(r["source"], 0) for r in fresh)
    candidates = [r for r in fresh if CONFIDENCE_TIER.get(r["source"], 0) == best_tier]
    latest = max(candidates, key=lambda r: r["created_at"])
    return latest["state"], latest["source"]


def _current_mode(conn, token, now):
    """Art des „frei“ aus dem Signal, das gerade zählt: "arbeiten" oder
    "reden" (Vorgabe; alte Clients schicken keine Art)."""
    _state, source = _aggregate_state(conn, token, now)
    if not source:
        return "reden"
    row = conn.execute(
        "SELECT mode FROM signals WHERE token = ? AND source = ?", (token, source)
    ).fetchone()
    return "arbeiten" if row is not None and row["mode"] == "arbeiten" else "reden"


def _own_status(conn, token, now):
    """Nur für das EIGENE Gerät: eigener Zustand + Restzeit des Signals, das
    gerade zählt. Verrät nichts über andere."""
    state, source = _aggregate_state(conn, token, now)
    remaining = None
    if source:
        row = conn.execute(
            "SELECT * FROM signals WHERE token = ? AND source = ?", (token, source)
        ).fetchone()
        remaining = max(0, int(row["created_at"] + row["ttl_seconds"] - now))
    return {"state": state, "source": source, "remaining_seconds": remaining,
            "mode": _current_mode(conn, token, now)}


def _recompute_participant_status(conn, token):
    now = time.time()
    state, source = _aggregate_state(conn, token, now)
    row = conn.execute(
        "SELECT * FROM participant_status WHERE token = ?", (token,)
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO participant_status (token, state, since, updated_at, source) "
            "VALUES (?, ?, ?, ?, ?)",
            (token, state, now, now, source),
        )
        return
    since = row["since"] if row["state"] == state else now
    conn.execute(
        "UPDATE participant_status SET state = ?, since = ?, updated_at = ?, source = ? "
        "WHERE token = ?",
        (state, since, now, source, token),
    )


def _stably_available(conn, token, now):
    live_state, _source = _aggregate_state(conn, token, now)
    if live_state != "available":
        return False
    row = conn.execute(
        "SELECT * FROM participant_status WHERE token = ?", (token,)
    ).fetchone()
    since = row["since"] if (row is not None and row["state"] == "available") else now
    return (now - since) >= STABILITY_WINDOW_SECONDS


def _send_webpush(conn, token, url, texts=PUSH_TEXTS):
    """Best-effort an JEDES Web-Push-Gerät der Person; 404/410 löscht nur
    diese tote Adresse. TTL = Match-Lebensdauer und Urgency high, sonst
    verwirft der Push-Dienst die Nachricht bei schlafendem Android-Gerät."""
    if webpush is None:
        return
    rows = conn.execute("SELECT * FROM push_endpoints WHERE token = ?", (token,)).fetchall()
    for row in rows:
        title, body = texts.get(row["lang"] or "de", texts["de"])
        subscription_info = {
            "endpoint": row["endpoint"],
            "keys": {"p256dh": row["p256dh"], "auth": row["auth"]},
        }
        try:
            webpush(
                subscription_info=subscription_info,
                data=json.dumps({"title": title, "body": body, "url": url}),
                vapid_private_key=VAPID_PRIVATE_KEY_PATH,
                vapid_claims={"sub": VAPID_CONTACT},
                ttl=MATCH_TTL_SECONDS,
                headers={"Urgency": "high"},
                timeout=10,
            )
        except WebPushException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status in (404, 410):
                conn.execute("DELETE FROM push_endpoints WHERE endpoint = ?", (row["endpoint"],))
                print(f"[push] Push-Adresse verfallen (HTTP {status}) — gelöscht.")
            else:
                print(f"[push] Fehler: {exc}")
        except Exception as exc:
            print(f"[push] Fehler: {exc}")


def _send_apns(conn, token, url, match_id, texts=PUSH_TEXTS, step=None):
    if not apns.configured():
        return
    rows = conn.execute("SELECT * FROM apns_devices WHERE token = ?", (token,)).fetchall()
    for row in rows:
        title, body = texts.get(row["lang"] or "de", texts["de"])
        payload = apns.build_payload(title, body, url, match_id)
        if step:
            # Handschlag: die App weiß so, ob die andere Seite wartet oder ob es losgeht.
            payload["step"] = step
        status, reason = apns.send(
            row["device_token"], row["environment"], row["topic"], payload,
            MATCH_TTL_SECONDS, collapse_id=f"hmu-{match_id}",
        )
        if apns.is_dead_token(status, reason):
            conn.execute("DELETE FROM apns_devices WHERE device_token = ?", (row["device_token"],))
            print(f"[apns] Gerät abgemeldet ({status} {reason}).")
        elif status != 200:
            print(f"[apns] Versand nicht bestätigt: {status} {reason}")


def _deliver_pushes_async(jobs):
    """Pushes NACH dem Schreiben der Match-Zeile in eigenem Faden: ein
    langsamer Push-Dienst hält weder die Sperre noch die Antwort auf."""
    if not jobs:
        return

    def run():
        with _db() as conn:
            for job in jobs:
                token, url, match_id = job[:3]
                kind = job[3] if len(job) > 3 else "reden"
                step = job[4] if len(job) > 4 else None
                if step == "waiting":
                    texts = PUSH_TEXTS_WAITING
                elif step == "go":
                    texts = PUSH_TEXTS_GO
                else:
                    texts = PUSH_TEXTS_WORK if kind == "arbeiten" else PUSH_TEXTS
                # Web-Push öffnet beim Antippen die App, nie direkt den Raum:
                # sonst ginge der Handschlag am Tipp vorbei.
                _send_webpush(conn, token, "/", texts)
                _send_apns(conn, token, url, match_id, texts, step)

    threading.Thread(target=run, daemon=True).start()


def _check_and_create_matches(conn, token):
    """Doppel-blind: schreibt nur eine GEMEINSAME Match-Zeile. Gibt die
    Push-Aufträge zurück (Versand nach dem Commit)."""
    jobs = []
    now = time.time()
    pairs = _pairs_for_token(conn, token)
    # Gewöhnliche Paare wie bisher zuerst; Kreis-Paare in zufälliger
    # Reihenfolge („der Server wählt eine Person“, K3).
    plain = [p for p in pairs if not p["circle_id"]]
    circ = [p for p in pairs if p["circle_id"]]
    random.shuffle(circ)
    for pair in plain + circ:
        pair_id = pair["pair_id"]
        if pair["paused_a"] or pair["paused_b"]:
            continue
        kind = "reden"
        if pair["circle_id"]:
            circle = conn.execute(
                "SELECT kind FROM circles WHERE circle_id = ?", (pair["circle_id"],)
            ).fetchone()
            if circle is None:
                continue
            kind = "arbeiten" if circle["kind"] == "arbeiten" else "reden"
            if conn.execute(
                "SELECT 1 FROM circle_members WHERE circle_id = ? AND token IN (?, ?) AND paused = 1",
                (pair["circle_id"], pair["token_a"], pair["token_b"]),
            ).fetchone():
                continue
            # Eine Person hat höchstens EINEN offenen Kreis-Treffer: kein
            # Rundruf an mehrere zugleich (R14 K3).
            if _token_has_open_match(conn, pair["token_a"], now) or _token_has_open_match(
                conn, pair["token_b"], now
            ):
                continue
        # Die Art des „frei“ muss zur Art des Paars passen: „frei zum
        # Arbeiten“ trifft nur im Kreis „Arbeiten“, „frei zum Reden“ nur dort,
        # wo geredet wird. Alte Clients senden keine Art = „reden“.
        if _current_mode(conn, pair["token_a"], now) != kind or _current_mode(
            conn, pair["token_b"], now
        ) != kind:
            continue
        if pair["last_matched_at"] and (now - pair["last_matched_at"]) < MATCH_COOLDOWN_SECONDS:
            continue
        existing = conn.execute(
            "SELECT 1 FROM pending_matches WHERE pair_id = ?", (pair_id,)
        ).fetchone()
        if existing is not None:
            continue
        _recompute_participant_status(conn, pair["token_a"])
        _recompute_participant_status(conn, pair["token_b"])
        if _stably_available(conn, pair["token_a"], now) and _stably_available(
            conn, pair["token_b"], now
        ):
            room_url = f"{ROOM_BASE}/ks-{uuid.uuid4().hex[:12]}"
            conn.execute(
                "INSERT INTO pending_matches (pair_id, room_url, created_at) VALUES (?, ?, ?)",
                (pair_id, room_url, now),
            )
            conn.execute(
                "UPDATE pairs SET last_matched_at = ? WHERE pair_id = ?", (now, pair_id)
            )
            for t in (pair["token_a"], pair["token_b"]):
                jobs.append((t, room_url, pair_id, kind))
    return jobs


def _token_has_open_match(conn, token, now):
    for p in _pairs_for_token(conn, token):
        pm = conn.execute(
            "SELECT created_at FROM pending_matches WHERE pair_id = ?", (p["pair_id"],)
        ).fetchone()
        if pm is not None and now - pm["created_at"] <= MATCH_TTL_SECONDS:
            return True
    return False


def _match_takt():
    """Takt im Hintergrund (Live-Test 20.11.2026): Ein Treffer entstand bisher nur,
    wenn ein Mitglied des Paars eine Anfrage schickte. Liegen beide Apps im
    Hintergrund, fragt niemand nach dem Stabilitätsfenster nach. Darum prüft
    dieser Takt alle Paare regelmäßig und stößt den Push selbst an."""
    intervall = max(5, min(30, STABILITY_WINDOW_SECONDS // 3 or 5))
    while True:
        time.sleep(intervall)
        try:
            jobs = []
            with _lock, _db() as conn:
                tokens = {r[0] for r in conn.execute("SELECT token_a FROM pairs")} | {
                    r[0] for r in conn.execute("SELECT token_b FROM pairs")}
                for t in tokens:
                    jobs += _check_and_create_matches(conn, t)
            if jobs:
                _deliver_pushes_async(jobs)
        except Exception as e:  # noqa: BLE001
            print(f"[match-takt] Fehler: {e}", flush=True)


threading.Thread(target=_match_takt, daemon=True).start()


def _pending_match_for_token(conn, token):
    now = time.time()
    for pair in _pairs_for_token(conn, token):
        pm = conn.execute(
            "SELECT * FROM pending_matches WHERE pair_id = ?", (pair["pair_id"],)
        ).fetchone()
        if pm is None:
            continue
        if now - pm["created_at"] > MATCH_TTL_SECONDS:
            conn.execute("DELETE FROM pending_matches WHERE pair_id = ?", (pair["pair_id"],))
            continue
        is_a = pair["token_a"] == token
        delivered_col = "delivered_a" if is_a else "delivered_b"
        conn.execute(
            f"UPDATE pending_matches SET {delivered_col} = 1 WHERE pair_id = ?",
            (pair["pair_id"],),
        )
        return pm["room_url"], pm["created_at"], pair["pair_id"], pair
    return None, None, None, None


def _handshake(pm, pair, token, now):
    """Handschlag-Zustand aus Sicht von `token`: eigener Tipp, Tipp der
    anderen Seite (je nur, solange er frisch ist) und ob es losgeht."""
    keys = pm.keys()
    is_a = pair["token_a"] == token
    mine = pm["ready_a" if is_a else "ready_b"] if "ready_a" in keys else None
    theirs = pm["ready_b" if is_a else "ready_a"] if "ready_a" in keys else None
    go_at = pm["go_at"] if "go_at" in keys else None
    fresh = lambda ts: ts is not None and now - ts <= READY_WAIT_SECONDS  # noqa: E731
    return {
        "self_ready": bool(go_at) or fresh(mine),
        "other_ready": bool(go_at) or fresh(theirs),
        "go": bool(go_at),
        "wait_until": (mine + READY_WAIT_SECONDS) if (fresh(mine) and not go_at) else None,
        "ready_wait_seconds": READY_WAIT_SECONDS,
    }


def _active_match_for(conn, pair_id, token):
    """(pair, pm) oder eine Fehler-Antwort, wenn `token` nicht im Paar ist oder
    kein Treffer mehr gilt."""
    pair = conn.execute("SELECT * FROM pairs WHERE pair_id = ?", (pair_id,)).fetchone()
    if pair is None or token not in (pair["token_a"], pair["token_b"]):
        return None, None, (jsonify({"error": "not_in_pair"}), 403)
    pm = conn.execute("SELECT * FROM pending_matches WHERE pair_id = ?", (pair_id,)).fetchone()
    if pm is None or time.time() - pm["created_at"] > MATCH_TTL_SECONDS:
        return None, None, (jsonify({"error": "no_active_match"}), 409)
    return pair, pm, None


def _mark_ready(conn, pair, pm, token, now):
    """Setzt den eigenen Tipp. Gibt (state, jobs) zurück: „go“, wenn die andere
    Seite schon (frisch) getippt hat, sonst „waiting“. Pushes nur beim
    Zustandswechsel: erster Tipp → Hinweis an die andere Seite; zweiter Tipp →
    „Los“ an die Seite, die gewartet hat."""
    is_a = pair["token_a"] == token
    col = "ready_a" if is_a else "ready_b"
    other = pair["token_b"] if is_a else pair["token_a"]
    hs = _handshake(pm, pair, token, now)
    if hs["go"]:
        return "go", []
    kind = "reden"
    if pair["circle_id"]:
        c = conn.execute("SELECT kind FROM circles WHERE circle_id = ?", (pair["circle_id"],)).fetchone()
        kind = "arbeiten" if c and c["kind"] == "arbeiten" else "reden"
    if hs["other_ready"]:
        conn.execute(f"UPDATE pending_matches SET {col} = ?, go_at = ? WHERE pair_id = ?",
                     (now, now, pair["pair_id"]))
        return "go", [(other, pm["room_url"], pair["pair_id"], kind, "go")]
    was_ready = hs["self_ready"]
    conn.execute(f"UPDATE pending_matches SET {col} = ? WHERE pair_id = ?", (now, pair["pair_id"]))
    jobs = [] if was_ready else [(other, pm["room_url"], pair["pair_id"], kind, "waiting")]
    return "waiting", jobs


@app.post("/matches/<pair_id>/ready")
def match_ready(pair_id):
    """„Jetzt verbinden“ getippt (Handschlag, 26.11.2026). Der Raum öffnet sich
    erst, wenn beide getippt haben. Antwort: state „waiting“ oder „go“."""
    body = request.get_json(silent=True) or {}
    token = _req_token(body)
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        pair, pm, err = _active_match_for(conn, pair_id, token)
        if err:
            return err
        now = time.time()
        state, jobs = _mark_ready(conn, pair, pm, token, now)
        pm = conn.execute("SELECT * FROM pending_matches WHERE pair_id = ?", (pair_id,)).fetchone()
        hs = _handshake(pm, pair, token, now)
        room_url = pm["room_url"]
    _deliver_pushes_async(jobs)
    return jsonify({"state": state, "room_url": room_url if state == "go" else None, **hs})


@app.post("/matches/<pair_id>/cancel")
def match_cancel(pair_id):
    """Eigenen Tipp zurücknehmen („Doch nicht warten“). Die andere Seite sieht
    danach nur, dass niemand mehr wartet. Nach „go“ gibt es nichts zurückzunehmen."""
    body = request.get_json(silent=True) or {}
    token = _req_token(body)
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        pair, pm, err = _active_match_for(conn, pair_id, token)
        if err:
            return err
        if not pm["go_at"]:
            col = "ready_a" if pair["token_a"] == token else "ready_b"
            conn.execute(f"UPDATE pending_matches SET {col} = NULL WHERE pair_id = ?", (pair_id,))
    return jsonify({"ok": True})


def _unknown():
    return jsonify({"error": "unknown_token"}), 404


# ---------------------------------------------------------------------------
# Kopplung
# ---------------------------------------------------------------------------


@app.post("/invites")
def create_invite():
    """Mit bekanntem Token: Einladung für diese Person (kein Geheimnis nötig).
    Ohne Token: neues Konto, braucht X-KS-Secret, falls gesetzt."""
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    with _lock, _db() as conn:
        if token:
            if not _token_known(conn, token):
                return _unknown()
        else:
            if INVITE_SECRET and request.headers.get("X-KS-Secret") != INVITE_SECRET:
                return jsonify({"error": "forbidden"}), 403
            token = _new_account(conn)
        code = _gen_invite_code()
        while conn.execute("SELECT 1 FROM invites WHERE code = ?", (code,)).fetchone():
            code = _gen_invite_code()
        now = time.time()
        inviter_name = _clean_name(body.get("name"))
        conn.execute(
            "INSERT INTO invites (code, token_a, created_at, inviter_name) VALUES (?, ?, ?, ?)",
            (code, token, now, inviter_name),
        )
    return jsonify({"invite_code": code, "token": token, "expires_at": now + INVITE_TTL_SECONDS})


def _clean_name(raw):
    """Anzeigename: nur Text, ohne Steuerzeichen, höchstens 40 Zeichen, leer = None."""
    if not isinstance(raw, str):
        return None
    name = "".join(ch for ch in raw if ch.isprintable()).strip()[:40]
    return name or None


def _invite_state(row):
    if row is None:
        return "unknown"
    if row["consumed"]:
        return "used"
    if time.time() - row["created_at"] > INVITE_TTL_SECONDS:
        return "expired"
    return "ok"


@app.get("/invites/<code>")
def invite_info(code):
    """Öffentlich: Zustand eines Einladungscodes und der beim Anlegen gespeicherte Einlader-Name.
    Der Name kommt nur bei gültigem Code zurück. Die Web-App zeigt ihn statt eines Link-Parameters."""
    code = "".join(ch for ch in code.upper() if ch.isalnum())[:8]
    with _lock, _db() as conn:
        row = conn.execute("SELECT * FROM invites WHERE code = ?", (code,)).fetchone()
    state = _invite_state(row)
    out = {"code": code, "state": state, "ttl_days": INVITE_TTL_SECONDS // 86400}
    if state == "ok":
        out["inviter_name"] = row["inviter_name"]
        out["expires_at"] = row["created_at"] + INVITE_TTL_SECONDS
    return jsonify(out)


@app.post("/invites/<code>/join")
def join_invite(code):
    """Mit bekanntem Token tritt dieselbe Person einem weiteren Kontakt bei
    (ein Token je Mensch). Ohne Token entsteht ein neues Konto."""
    code = code.strip().upper()
    body = request.get_json(force=True, silent=True) or {}
    own = _req_token(body)
    with _lock, _db() as conn:
        row = conn.execute("SELECT * FROM invites WHERE code = ?", (code,)).fetchone()
        if row is None:
            return jsonify({"error": "unknown_invite_code"}), 404
        if row["consumed"]:
            return jsonify({"error": "invite_already_used"}), 409
        if time.time() - row["created_at"] > INVITE_TTL_SECONDS:
            return jsonify({"error": "invite_expired"}), 410
        if own and _token_known(conn, own):
            token_b = own
        elif own:
            return _unknown()
        else:
            token_b = _new_account(conn)
        if token_b == row["token_a"]:
            return jsonify({"error": "own_invite"}), 409
        exists = conn.execute(
            "SELECT pair_id FROM pairs WHERE (token_a = ? AND token_b = ?) OR (token_a = ? AND token_b = ?)",
            (row["token_a"], token_b, token_b, row["token_a"]),
        ).fetchone()
        conn.execute("UPDATE invites SET consumed = 1 WHERE code = ?", (code,))
        inviter_name = row["inviter_name"]
        if exists:
            return jsonify({"token": token_b, "pair_id": exists["pair_id"], "already_paired": True,
                            "inviter_name": inviter_name})
        pair_id = uuid.uuid4().hex
        conn.execute(
            "INSERT INTO pairs (pair_id, token_a, token_b, created_at, invite_code) VALUES (?, ?, ?, ?, ?)",
            (pair_id, row["token_a"], token_b, time.time(), code),
        )
    return jsonify({"token": token_b, "pair_id": pair_id, "inviter_name": inviter_name})


# ---------------------------------------------------------------------------
# Kontakte (Liste, Pausieren, Entfernen) — Namen speichert nur das Gerät
# ---------------------------------------------------------------------------


@app.get("/contacts")
def contacts():
    token = _req_token()
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        out = []
        for p in _pairs_for_token(conn, token):
            if p["circle_id"]:
                continue  # Kreis-Paare sind keine Kontakte (eigene Liste /circles)
            mine = "paused_a" if p["token_a"] == token else "paused_b"
            out.append({
                "pair_id": p["pair_id"],
                "invite_code": p["invite_code"],
                "created_at": p["created_at"],
                "paused": bool(p[mine]),
                "invited_by_me": p["token_a"] == token,
            })
        now = time.time()
        invites = [
            {"code": r["code"], "created_at": r["created_at"], "expires_at": r["created_at"] + INVITE_TTL_SECONDS}
            for r in conn.execute(
                "SELECT * FROM invites WHERE token_a = ? AND consumed = 0", (token,)
            ).fetchall()
            if now - r["created_at"] <= INVITE_TTL_SECONDS
        ]
        status = _own_status(conn, token, now)
    return jsonify({"contacts": out, "open_invites": invites, "me": status})


@app.post("/contacts/<pair_id>/pause")
def pause_contact(pair_id):
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    paused = 1 if body.get("paused") else 0
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        p = conn.execute("SELECT * FROM pairs WHERE pair_id = ?", (pair_id,)).fetchone()
        if p is None or token not in (p["token_a"], p["token_b"]) or p["circle_id"]:
            return jsonify({"error": "unknown_contact"}), 404
        col = "paused_a" if p["token_a"] == token else "paused_b"
        conn.execute(f"UPDATE pairs SET {col} = ? WHERE pair_id = ?", (paused, pair_id))
        if paused:
            conn.execute("DELETE FROM pending_matches WHERE pair_id = ?", (pair_id,))
    return jsonify({"ok": True, "paused": bool(paused)})


@app.delete("/contacts/<pair_id>")
def remove_contact(pair_id):
    token = _req_token()
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        p = conn.execute("SELECT * FROM pairs WHERE pair_id = ?", (pair_id,)).fetchone()
        if p is None or token not in (p["token_a"], p["token_b"]) or p["circle_id"]:
            return jsonify({"error": "unknown_contact"}), 404
        conn.execute("DELETE FROM pending_matches WHERE pair_id = ?", (pair_id,))
        conn.execute("DELETE FROM pairs WHERE pair_id = ?", (pair_id,))
    return jsonify({"ok": True})


@app.delete("/invites/<code>")
def withdraw_invite(code):
    token = _req_token()
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        conn.execute("DELETE FROM invites WHERE code = ? AND token_a = ? AND consumed = 0", (code.upper(), token))
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Kreise (20.11.2026): bis MAX_CIRCLE_MEMBERS Personen, Art normal|arbeiten.
#
# Auflagen R14: Das „frei“ bleibt auf dem Server (K1). Ein Treffer entsteht
# nur paarweise zwischen zwei Mitgliedern; Meldung nur an diese zwei (K2),
# je Person höchstens ein offener Kreis-Treffer, kein Rundruf (K3). Keine
# Liste, wer frei ist — /circles zeigt nur Mitglieder und Namen. Kein offener
# Raum: der Raum entsteht erst mit dem Treffer, zu zweit (A1, A2). Keine
# Sitzungslänge an den Partner (A3).
# ---------------------------------------------------------------------------


def _gen_circle_code():
    # 8 Zeichen (Paar-Codes haben 6): die Länge unterscheidet die beiden.
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(8))


def _clean_text(v, n=40):
    v = (v or "").strip() if isinstance(v, str) else ""
    return re.sub(r"\s+", " ", v)[:n]


def _circle_member(conn, circle_id, token):
    return conn.execute(
        "SELECT * FROM circle_members WHERE circle_id = ? AND token = ?", (circle_id, token)
    ).fetchone()


def _new_circle_invite(conn, circle_id, token):
    code = _gen_circle_code()
    while conn.execute("SELECT 1 FROM circle_invites WHERE code = ?", (code,)).fetchone():
        code = _gen_circle_code()
    now = time.time()
    conn.execute(
        "INSERT INTO circle_invites (code, circle_id, created_by, created_at) VALUES (?, ?, ?, ?)",
        (code, circle_id, token, now),
    )
    return {"code": code, "created_at": now, "expires_at": now + CIRCLE_INVITE_TTL_SECONDS}


def _drop_circle_if_empty(conn, circle_id):
    left = conn.execute(
        "SELECT COUNT(*) FROM circle_members WHERE circle_id = ?", (circle_id,)
    ).fetchone()[0]
    if left == 0:
        conn.execute("DELETE FROM circle_invites WHERE circle_id = ?", (circle_id,))
        conn.execute("DELETE FROM circles WHERE circle_id = ?", (circle_id,))


def _remove_member(conn, circle_id, token):
    for p in conn.execute(
        "SELECT pair_id FROM pairs WHERE circle_id = ? AND (token_a = ? OR token_b = ?)",
        (circle_id, token, token),
    ).fetchall():
        conn.execute("DELETE FROM pending_matches WHERE pair_id = ?", (p["pair_id"],))
        conn.execute("DELETE FROM pairs WHERE pair_id = ?", (p["pair_id"],))
    conn.execute("DELETE FROM circle_members WHERE circle_id = ? AND token = ?", (circle_id, token))
    conn.execute("DELETE FROM circle_invites WHERE circle_id = ? AND created_by = ?", (circle_id, token))
    _drop_circle_if_empty(conn, circle_id)


def _circle_view(conn, circle, token, now):
    members = conn.execute(
        "SELECT * FROM circle_members WHERE circle_id = ? ORDER BY joined_at", (circle["circle_id"],)
    ).fetchall()
    mine = next((m for m in members if m["token"] == token), None)
    invites = [
        {"code": r["code"], "created_at": r["created_at"],
         "expires_at": r["created_at"] + CIRCLE_INVITE_TTL_SECONDS}
        for r in conn.execute(
            "SELECT * FROM circle_invites WHERE circle_id = ? AND created_by = ?",
            (circle["circle_id"], token),
        ).fetchall()
        if now - r["created_at"] <= CIRCLE_INVITE_TTL_SECONDS
    ]
    return {
        "circle_id": circle["circle_id"],
        "name": circle["name"],
        "kind": circle["kind"],
        "created_by_me": circle["created_by"] == token,
        "my_name": mine["display_name"] if mine else None,
        "paused": bool(mine["paused"]) if mine else False,
        # Nur wer dazugehört, nie wer gerade frei ist (K1).
        "members": [{"name": m["display_name"], "is_me": m["token"] == token} for m in members],
        "member_count": len(members),
        "max_members": MAX_CIRCLE_MEMBERS,
        "open_invites": invites,
    }


@app.get("/circles")
def list_circles():
    token = _req_token()
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        now = time.time()
        rows = conn.execute(
            "SELECT c.* FROM circles c JOIN circle_members m ON m.circle_id = c.circle_id "
            "WHERE m.token = ? ORDER BY m.joined_at", (token,)
        ).fetchall()
        out = [_circle_view(conn, c, token, now) for c in rows]
    return jsonify({"circles": out, "max_members": MAX_CIRCLE_MEMBERS,
                    "has_work_circle": any(c["kind"] == "arbeiten" for c in out)})


@app.post("/circles")
def create_circle():
    """{name, kind: normal|arbeiten, my_name}. Mit Token; ohne Token neues
    Konto (wie POST /invites, braucht X-KS-Secret, falls gesetzt)."""
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    name = _clean_text(body.get("name"))
    kind = body.get("kind") if body.get("kind") in CIRCLE_KINDS else "normal"
    my_name = _clean_text(body.get("my_name"))
    if not name:
        return jsonify({"error": "missing_circle_name"}), 400
    with _lock, _db() as conn:
        if token:
            if not _token_known(conn, token):
                return _unknown()
        else:
            if INVITE_SECRET and request.headers.get("X-KS-Secret") != INVITE_SECRET:
                return jsonify({"error": "forbidden"}), 403
            token = _new_account(conn)
        now = time.time()
        circle_id = uuid.uuid4().hex
        conn.execute(
            "INSERT INTO circles (circle_id, name, kind, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (circle_id, name, kind, token, now),
        )
        conn.execute(
            "INSERT INTO circle_members (circle_id, token, display_name, joined_at) VALUES (?, ?, ?, ?)",
            (circle_id, token, my_name or None, now),
        )
        inv = _new_circle_invite(conn, circle_id, token)
        circle = conn.execute("SELECT * FROM circles WHERE circle_id = ?", (circle_id,)).fetchone()
        view = _circle_view(conn, circle, token, now)
    return jsonify({"token": token, "circle": view, "invite_code": inv["code"],
                    "expires_at": inv["expires_at"]})


@app.post("/circles/<circle_id>/invites")
def circle_invite(circle_id):
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        if _circle_member(conn, circle_id, token) is None:
            return jsonify({"error": "unknown_circle"}), 404
        n = conn.execute("SELECT COUNT(*) FROM circle_members WHERE circle_id = ?", (circle_id,)).fetchone()[0]
        if n >= MAX_CIRCLE_MEMBERS:
            return jsonify({"error": "circle_full", "max_members": MAX_CIRCLE_MEMBERS}), 409
        inv = _new_circle_invite(conn, circle_id, token)
    return jsonify({"invite_code": inv["code"], "expires_at": inv["expires_at"]})


@app.delete("/circles/invites/<code>")
def withdraw_circle_invite(code):
    token = _req_token()
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        conn.execute("DELETE FROM circle_invites WHERE code = ? AND created_by = ?", (code.strip().upper(), token))
    return jsonify({"ok": True})


@app.post("/circles/join/<code>")
def join_circle(code):
    """Ein Kreis-Code gilt CIRCLE_INVITE_TTL lang für mehrere Personen, bis der
    Kreis voll ist. {my_name}. Ohne Token entsteht ein neues Konto."""
    code = code.strip().upper()
    body = request.get_json(force=True, silent=True) or {}
    own = _req_token(body)
    my_name = _clean_text(body.get("my_name"))
    with _lock, _db() as conn:
        inv = conn.execute("SELECT * FROM circle_invites WHERE code = ?", (code,)).fetchone()
        if inv is None:
            return jsonify({"error": "unknown_circle_code"}), 404
        now = time.time()
        if now - inv["created_at"] > CIRCLE_INVITE_TTL_SECONDS:
            return jsonify({"error": "circle_invite_expired"}), 410
        circle = conn.execute("SELECT * FROM circles WHERE circle_id = ?", (inv["circle_id"],)).fetchone()
        if circle is None:
            return jsonify({"error": "unknown_circle_code"}), 404
        if own and not _token_known(conn, own):
            return _unknown()
        if own and _circle_member(conn, circle["circle_id"], own) is not None:
            return jsonify({"token": own, "circle": _circle_view(conn, circle, own, now),
                            "already_member": True})
        members = [r["token"] for r in conn.execute(
            "SELECT token FROM circle_members WHERE circle_id = ?", (circle["circle_id"],)).fetchall()]
        if len(members) >= MAX_CIRCLE_MEMBERS:
            return jsonify({"error": "circle_full", "max_members": MAX_CIRCLE_MEMBERS}), 409
        token = own or _new_account(conn)
        conn.execute(
            "INSERT INTO circle_members (circle_id, token, display_name, joined_at) VALUES (?, ?, ?, ?)",
            (circle["circle_id"], token, my_name or None, now),
        )
        # Intern ein Paar je Mitglied (nur für das paarweise Matching).
        for other in members:
            conn.execute(
                "INSERT INTO pairs (pair_id, token_a, token_b, created_at, circle_id) VALUES (?, ?, ?, ?, ?)",
                (uuid.uuid4().hex, other, token, now, circle["circle_id"]),
            )
        view = _circle_view(conn, circle, token, now)
    return jsonify({"token": token, "circle": view})


@app.post("/circles/<circle_id>/leave")
def leave_circle(circle_id):
    """Austreten. Die anderen erfahren nicht, warum (wie beim Entfernen eines
    Kontakts); der Name verschwindet aus der Mitgliederliste."""
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        if _circle_member(conn, circle_id, token) is None:
            return jsonify({"error": "unknown_circle"}), 404
        _remove_member(conn, circle_id, token)
    return jsonify({"ok": True})


@app.post("/circles/<circle_id>/me")
def circle_me(circle_id):
    """Eigenen Namen im Kreis ändern und/oder den Kreis für sich pausieren
    ({my_name?, paused?}). Pausieren sieht niemand."""
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        if _circle_member(conn, circle_id, token) is None:
            return jsonify({"error": "unknown_circle"}), 404
        if "my_name" in body:
            conn.execute("UPDATE circle_members SET display_name = ? WHERE circle_id = ? AND token = ?",
                         (_clean_text(body.get("my_name")) or None, circle_id, token))
        if "paused" in body:
            paused = 1 if body.get("paused") else 0
            conn.execute("UPDATE circle_members SET paused = ? WHERE circle_id = ? AND token = ?",
                         (paused, circle_id, token))
            if paused:
                for p in conn.execute(
                    "SELECT pair_id FROM pairs WHERE circle_id = ? AND (token_a = ? OR token_b = ?)",
                    (circle_id, token, token)).fetchall():
                    conn.execute("DELETE FROM pending_matches WHERE pair_id = ?", (p["pair_id"],))
        circle = conn.execute("SELECT * FROM circles WHERE circle_id = ?", (circle_id,)).fetchone()
        view = _circle_view(conn, circle, token, time.time())
    return jsonify({"ok": True, "circle": view})


# ---------------------------------------------------------------------------
# Konto löschen (DSGVO Art. 17)
# ---------------------------------------------------------------------------


@app.delete("/account")
def delete_account():
    """Löscht sofort alles, was zu diesem Token gehört: Konto, Signale,
    Status, Kopplungen samt offener Matches, Einladungen, Push-Geräte.
    Die Kontakte behalten ihr eigenes Konto; das Paar verschwindet einfach
    (sie erfahren nicht, warum — wie beim Entfernen eines Kontakts)."""
    token = _req_token()
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        counts = {}
        pair_ids = [p["pair_id"] for p in _pairs_for_token(conn, token)]
        for pid in pair_ids:
            conn.execute("DELETE FROM pending_matches WHERE pair_id = ?", (pid,))
        counts["contacts"] = conn.execute(
            "DELETE FROM pairs WHERE token_a = ? OR token_b = ?", (token, token)
        ).rowcount
        counts["invites"] = conn.execute("DELETE FROM invites WHERE token_a = ?", (token,)).rowcount
        counts["signals"] = conn.execute("DELETE FROM signals WHERE token = ?", (token,)).rowcount
        conn.execute("DELETE FROM participant_status WHERE token = ?", (token,))
        counts["push_devices"] = conn.execute("DELETE FROM push_endpoints WHERE token = ?", (token,)).rowcount
        conn.execute("DELETE FROM push_subscriptions WHERE token = ?", (token,))
        counts["apns_devices"] = conn.execute("DELETE FROM apns_devices WHERE token = ?", (token,)).rowcount
        circle_ids = [r["circle_id"] for r in conn.execute(
            "SELECT circle_id FROM circle_members WHERE token = ?", (token,)).fetchall()]
        counts["circles"] = conn.execute("DELETE FROM circle_members WHERE token = ?", (token,)).rowcount
        for cid in circle_ids:
            _drop_circle_if_empty(conn, cid)
        conn.execute("DELETE FROM accounts WHERE token = ?", (token,))
    return jsonify({"ok": True, "deleted": counts})


# ---------------------------------------------------------------------------
# Signale
# ---------------------------------------------------------------------------


@app.post("/signal")
def signal():
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    source = body.get("source")
    state = body.get("state")
    ttl_seconds = body.get("ttl_seconds")
    note = body.get("note")
    mode = body.get("mode") if body.get("mode") in MODES else None

    if not token or source not in CONFIDENCE_TIER or state not in ("available", "unavailable"):
        return jsonify({"error": "invalid_signal"}), 400
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or ttl_seconds <= 0:
        ttl_seconds = DEFAULT_TTL_SECONDS[source]
    if source == "gesture" and state == "available":
        ttl_seconds = max(GESTURE_FREE_MIN_SECONDS, min(ttl_seconds, GESTURE_FREE_MAX_SECONDS))
    ttl_seconds = min(ttl_seconds, MAX_SIGNAL_TTL_SECONDS)

    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        _upsert_signal(conn, token, source, state, ttl_seconds, note, mode)
        _recompute_participant_status(conn, token)
        jobs = _check_and_create_matches(conn, token)
        me = _own_status(conn, token, time.time())
    _deliver_pushes_async(jobs)
    return jsonify({"ok": True, "me": me})


def _webhook(token, signal_name):
    state = WEBHOOK_SIGNALS.get(signal_name)
    if state is None:
        return jsonify({"error": "unknown_signal_name", "known": sorted(WEBHOOK_SIGNALS)}), 404
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        _upsert_signal(conn, token, "ios_shortcut", state, DEFAULT_TTL_SECONDS["ios_shortcut"], note=signal_name)
        _recompute_participant_status(conn, token)
        jobs = _check_and_create_matches(conn, token)
    _deliver_pushes_async(jobs)
    return jsonify({"ok": True})


@app.get("/w/<token>/<signal_name>")
def webhook_signal_legacy(token, signal_name):
    """Alte Form mit Token im Pfad (Kurzbefehle v0.5). Im Log geschwärzt."""
    return _webhook(token, signal_name)


@app.route("/w/<signal_name>", methods=["GET", "POST"])
def webhook_signal(signal_name):
    """Neue Form: Token im Header (Kurzbefehl „Inhalt von URL abrufen“ kann
    Header setzen)."""
    return _webhook(_req_token(), signal_name)


@app.get("/poll")
def poll():
    token = _req_token()
    if not token:
        return jsonify({"error": "missing_token"}), 400
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        jobs = _check_and_create_matches(conn, token)
        room_url, created_at, pair_id, pair = _pending_match_for_token(conn, token)
        extra = {"kind": "reden"}
        hs = {}
        if pair is not None:
            pm = conn.execute("SELECT * FROM pending_matches WHERE pair_id = ?", (pair_id,)).fetchone()
            if pm is not None:
                hs = _handshake(pm, pair, token, time.time())
        if pair is not None and pair["circle_id"]:
            # Kreis-Treffer: beide erfahren gleichzeitig nur, MIT WEM aus dem
            # Kreis der Treffer ist (Name, den die Person sich im Kreis gab).
            circle = conn.execute(
                "SELECT * FROM circles WHERE circle_id = ?", (pair["circle_id"],)
            ).fetchone()
            other = pair["token_b"] if pair["token_a"] == token else pair["token_a"]
            om = conn.execute(
                "SELECT display_name FROM circle_members WHERE circle_id = ? AND token = ?",
                (pair["circle_id"], other),
            ).fetchone()
            extra = {
                "kind": "arbeiten" if circle and circle["kind"] == "arbeiten" else "reden",
                "circle_id": pair["circle_id"],
                "circle_name": circle["name"] if circle else None,
                "partner_name": om["display_name"] if om else None,
            }
    _deliver_pushes_async(jobs)
    if room_url:
        # pair_id ist neu (B2): beide erfahren gleichzeitig, MIT WEM das
        # gemeinsame Match ist — kein einseitiger Zustand, nur das Match.
        # room_url bleibt für ältere Clients drin (die öffnen sofort); neue
        # Clients öffnen den Raum erst bei go = true (Handschlag).
        return jsonify({"matched": True, "room_url": room_url, "created_at": created_at,
                        "pair_id": pair_id, **extra, **hs})
    return jsonify({"matched": False})


@app.route("/rooms/<pair_id>/token", methods=["GET", "POST"])
def room_token(pair_id):
    """LiveKit-Zugang für den Anruf in der App (20.11.2026).

    Nur für die zwei Mitglieder dieses Paars und nur, solange ihr gemeinsamer
    Treffer gilt (MATCH_TTL). Der Client ruft das erst auf, wenn die Person
    bewusst „Verbinden“ tippt (Leitplanke 6: nie automatisch verbinden).
    Ohne LiveKit-Konfiguration: 404 + Rückfall-Adresse (Jitsi).
    """
    body = request.get_json(silent=True) or {}
    token = _req_token(body)
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        pair, pm, err = _active_match_for(conn, pair_id, token)
        if err:
            return err
        room_url = pm["room_url"]
        # Wer den Raum-Zugang holt, ist bereit (ältere Clients ohne /ready
        # zählen so trotzdem für den Handschlag der anderen Seite).
        _state, ready_jobs = _mark_ready(conn, pair, pm, token, time.time())
    _deliver_pushes_async(ready_jobs)
    cfg = livekit_token.load_config()
    if cfg is None:
        return jsonify({"error": "livekit_off", "fallback_url": room_url}), 404
    room = livekit_token.room_from_url(room_url)
    jwt = livekit_token.make_token(cfg, room, livekit_token.identity_for(pair_id, token),
                                   name=(body.get("name") or "")[:40])
    return jsonify({"livekit_url": cfg["url"], "token": jwt, "room": room,
                    "fallback_url": room_url, "expires_in": 15 * 60})


@app.get("/me")
def me():
    """Eigener Zustand für die Anzeige auf dem eigenen Gerät."""
    token = _req_token()
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        return jsonify(_own_status(conn, token, time.time()))


# ---------------------------------------------------------------------------
# Web Push (PWA) und APNs (native App)
# ---------------------------------------------------------------------------


def _ensure_vapid_keys():
    if os.path.exists(VAPID_PRIVATE_KEY_PATH):
        return
    from py_vapid import Vapid01

    v = Vapid01()
    v.generate_keys()
    v.save_key(VAPID_PRIVATE_KEY_PATH)
    print(f"[push] Neues VAPID-Schlüsselpaar erzeugt: {VAPID_PRIVATE_KEY_PATH}")


def _vapid_public_key_b64url():
    import base64

    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from py_vapid import Vapid01

    v = Vapid01.from_file(VAPID_PRIVATE_KEY_PATH)
    raw = v.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


@app.get("/vapid_public_key")
def vapid_public_key():
    if webpush is None:
        return jsonify({"error": "pywebpush_not_installed"}), 501
    return jsonify({"publicKey": _vapid_public_key_b64url()})


@app.post("/push/subscribe")
def push_subscribe():
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    subscription = body.get("subscription") or {}
    endpoint = subscription.get("endpoint")
    keys = subscription.get("keys") or {}
    p256dh, auth = keys.get("p256dh"), keys.get("auth")
    lang = body.get("lang") if body.get("lang") in PUSH_TEXTS else "de"
    if not token or not endpoint or not p256dh or not auth:
        return jsonify({"error": "invalid_subscription"}), 400
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        conn.execute(
            """
            INSERT INTO push_endpoints (endpoint, token, p256dh, auth, created_at, lang)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(endpoint) DO UPDATE SET
                token = excluded.token, p256dh = excluded.p256dh,
                auth = excluded.auth, created_at = excluded.created_at, lang = excluded.lang
            """,
            (endpoint, token, p256dh, auth, time.time(), lang),
        )
    return jsonify({"ok": True})


_APNS_TOKEN_RE = re.compile(r"^[0-9a-fA-F]{64,200}$")


@app.post("/apns/register")
def apns_register():
    """Native App meldet ihr Gerät an: {device_token, environment
    ("sandbox"|"production"), topic (Bundle-ID), lang}. Ein Gerät gehört
    immer genau einem Konto; ein neues Konto auf demselben Gerät übernimmt
    es."""
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    device = (body.get("device_token") or "").strip()
    env = body.get("environment") if body.get("environment") in apns.APNS_HOSTS else "production"
    topic = body.get("topic") or None
    if topic and not re.match(r"^[A-Za-z0-9.\-]{3,155}$", topic):
        return jsonify({"error": "invalid_topic"}), 400
    lang = body.get("lang") if body.get("lang") in PUSH_TEXTS else "de"
    if not _APNS_TOKEN_RE.match(device):
        return jsonify({"error": "invalid_device_token"}), 400
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        conn.execute(
            """
            INSERT INTO apns_devices (device_token, token, environment, topic, lang, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(device_token) DO UPDATE SET token = excluded.token,
                environment = excluded.environment, topic = excluded.topic,
                lang = excluded.lang, created_at = excluded.created_at
            """,
            (device.lower(), token, env, topic, lang, time.time()),
        )
    return jsonify({"ok": True, "apns_active": apns.configured()})


@app.delete("/apns/register")
def apns_unregister():
    body = request.get_json(force=True, silent=True) or {}
    token = _req_token(body)
    device = (body.get("device_token") or request.args.get("device_token") or "").lower()
    with _lock, _db() as conn:
        if not _token_known(conn, token):
            return _unknown()
        conn.execute("DELETE FROM apns_devices WHERE device_token = ? AND token = ?", (device, token))
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Testrückmeldungen (Testpersonen) — getrennt von Konten, kein Token nötig
# ---------------------------------------------------------------------------


def _cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return resp


@app.route("/feedback", methods=["POST", "OPTIONS"])
def feedback():
    if request.method == "OPTIONS":
        return _cors(Response(status=204))
    raw = request.get_data(cache=False) or b""
    if len(raw) > FEEDBACK_MAX_BYTES:
        return _cors(jsonify({"error": "too_large"})), 413
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return _cors(jsonify({"error": "invalid_json"})), 400
    if not isinstance(data, dict):
        return _cors(jsonify({"error": "invalid_json"})), 400
    data.pop("token", None)  # nie einen Token zusammen mit Antworten ablegen
    with _lock, _db() as conn:
        cur = conn.execute(
            "INSERT INTO feedback (created_at, data) VALUES (?, ?)",
            (time.time(), json.dumps(data, ensure_ascii=False)),
        )
        fid = cur.lastrowid
    return _cors(jsonify({"ok": True, "id": fid}))


# ---------------------------------------------------------------------------
# Auslieferung der PWA
# ---------------------------------------------------------------------------


@app.get("/manifest.json")
def manifest():
    """Name aus KS_APP_NAME — die Namensfrage (Strang R3) ändert nur eine
    Umgebungsvariable."""
    with open(os.path.join(STATIC_DIR, "manifest.json"), encoding="utf-8") as f:
        m = json.load(f)
    m["name"] = APP_NAME
    m["short_name"] = APP_NAME[:12]
    return Response(json.dumps(m, ensure_ascii=False), mimetype="application/manifest+json")


@app.get("/config.json")
def client_config():
    return jsonify({
        "app_name": APP_NAME,
        "stability_window_seconds": STABILITY_WINDOW_SECONDS,
        "match_ttl_seconds": MATCH_TTL_SECONDS,
        "ready_wait_seconds": READY_WAIT_SECONDS,
        "handshake": True,
        "invite_needs_secret": bool(INVITE_SECRET),
        "call": "livekit" if livekit_token.load_config() else "jitsi",
        # Für den Datenschutztext: Host des Jitsi-Raums, den die Web-App öffnet.
        "room_host": urlparse(ROOM_BASE).netloc or ROOM_BASE,
        "circles": True,
        "max_circle_members": MAX_CIRCLE_MEMBERS,
        "modes": list(MODES),
        "free_min_minutes": GESTURE_FREE_MIN_SECONDS // 60,
        "free_max_minutes": GESTURE_FREE_MAX_SECONDS // 60,
    })


@app.get("/j/<code>")
@app.get("/j/<code>/<name>")
def invite_link(code, name=None):
    """Einladungslink für Messenger: reine https-Adresse ohne & (Signal/WhatsApp machen sie ganz klickbar).
    Führt zur Web-App mit eingetragenem Code; dort gibt es auch den Knopf „In der App öffnen“."""
    # Der Name im Pfad wird ignoriert: er ist fälschbar. Den echten Einlader-Namen holt die
    # Web-App über GET /invites/<code> (gespeichert beim Anlegen).
    code = "".join(ch for ch in code.upper() if ch.isalnum())[:8]
    return redirect(f"/?code={code}", code=302)


@app.get("/")
def pwa_index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.get("/test")
def test_page():
    return send_from_directory(STATIC_DIR, "test.html")


@app.get("/healthz")
def healthz():
    return jsonify({"ok": True})


@app.get("/<path:filename>")
def pwa_static(filename):
    resp = send_from_directory(STATIC_DIR, filename)
    if filename == "sw.js":
        resp.headers["Cache-Control"] = "no-cache"
        resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@app.after_request
def _security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.path in ("/", "/test") or request.path.endswith(".html"):
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
    return resp


class _TokenSchwaerzer(logging.Filter):
    """Zugriffs-Log ohne Tokens (DSGVO Art. 25): ?token=… und /w/<token>/…"""

    _muster = re.compile(r"(token=|/w/)([A-Za-z0-9_-]{20,})")

    def filter(self, record):
        record.msg = self._muster.sub(r"\1***", str(record.msg))
        if record.args and isinstance(record.args, tuple):
            record.args = tuple(
                self._muster.sub(r"\1***", a) if isinstance(a, str) else a for a in record.args
            )
        return True


def startup():
    """Gemeinsamer Start für Dev-Server und gunicorn (wsgi.py)."""
    logging.getLogger("werkzeug").addFilter(_TokenSchwaerzer())
    logging.getLogger("gunicorn.access").addFilter(_TokenSchwaerzer())
    _init_db()
    if webpush is not None:
        _ensure_vapid_keys()
    else:
        print("[push] pywebpush nicht installiert — Web Push aus.")
    print(f"[apns] {'aktiv' if apns.configured() else 'aus (KS_APNS_* nicht gesetzt)'}")


if __name__ == "__main__":
    startup()
    port = int(os.environ.get("KS_PORT", 8420))
    host = os.environ.get("KS_HOST", "0.0.0.0")
    app.run(host=host, port=port, threaded=True)
