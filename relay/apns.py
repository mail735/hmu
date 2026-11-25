"""
HMU Relay — APNs-Versand (Apple Push Notification service) für die native
iPhone-/Mac-App. Schnittstelle: SCHNITTSTELLE_APNs*.md im Projektordner
„2026-11-20_HMU-Endspurt“.

Bewusst ohne neue Signalquelle: APNs ist nur ein Weckruf NACH einem
gemeinsamen Match (Doppel-Blind bleibt serverseitig, Leitplanke 1). Die
Mitteilung enthält nie den Zustand der anderen Person, nur „ihr habt beide
gerade Zeit“ und die Raum-Adresse.

Aktiv nur, wenn alle drei gesetzt sind (sonst still aus, Relay läuft weiter):
    KS_APNS_KEY_PATH   Pfad zur .p8-Datei (Apple Developer → Keys, „APNs“)
    KS_APNS_KEY_ID     Key-ID (10 Zeichen)
    KS_APNS_TEAM_ID    Team-ID (7MBM4G9P7M)
Optional:
    KS_APNS_TOPIC      Bundle-ID, falls das Gerät keine mitschickt
                       (Standard com.jakobschmitt.KontextScheduler)

Token-Authentifizierung (JWT, ES256) statt Zertifikat: ein Schlüssel für
Sandbox und Produktion, kein jährliches Erneuern. Das JWT wird ~50 Min
wiederverwendet (Apple lehnt mehr als ein neues Token je 20 Min ab und
akzeptiert eines höchstens 60 Min).
"""

import base64
import json
import os
import threading
import time

APNS_HOSTS = {
    "sandbox": "https://api.sandbox.push.apple.com",
    "production": "https://api.push.apple.com",
}

KEY_PATH = os.environ.get("KS_APNS_KEY_PATH")
KEY_ID = os.environ.get("KS_APNS_KEY_ID")
TEAM_ID = os.environ.get("KS_APNS_TEAM_ID")
DEFAULT_TOPIC = os.environ.get("KS_APNS_TOPIC", "com.jakobschmitt.KontextScheduler")

_jwt_lock = threading.Lock()
_jwt_cache = {"token": None, "iat": 0}


def configured():
    return bool(KEY_PATH and KEY_ID and TEAM_ID and os.path.exists(KEY_PATH))


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def make_jwt(key_pem: bytes, key_id: str, team_id: str, now: int) -> str:
    """ES256-JWT nach Apple-Vorgabe. Getrennt testbar (Selbsttest erzeugt
    einen Wegwerf-Schlüssel und prüft die Signatur)."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

    key = serialization.load_pem_private_key(key_pem, password=None)
    header = _b64url(json.dumps({"alg": "ES256", "kid": key_id}, separators=(",", ":")).encode())
    claims = _b64url(json.dumps({"iss": team_id, "iat": now}, separators=(",", ":")).encode())
    signing_input = f"{header}.{claims}".encode()
    der = key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    raw = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return f"{header}.{claims}.{_b64url(raw)}"


def _current_jwt():
    with _jwt_lock:
        now = int(time.time())
        if _jwt_cache["token"] and now - _jwt_cache["iat"] < 50 * 60:
            return _jwt_cache["token"]
        with open(KEY_PATH, "rb") as f:
            token = make_jwt(f.read(), KEY_ID, TEAM_ID, now)
        _jwt_cache.update(token=token, iat=now)
        return token


def build_payload(title, body, room_url, match_id):
    """Alert mit „Verbinden“-Kategorie. interruption-level time-sensitive:
    durchbricht einen Fokus nur, wenn die Person das in iOS erlaubt hat
    (Entitlement „Time Sensitive Notifications“ in der App nötig)."""
    return {
        "aps": {
            "alert": {"title": title, "body": body},
            "sound": "default",
            "category": "HMU_MATCH",
            "thread-id": "hmu-match",
            "interruption-level": "time-sensitive",
            "relevance-score": 1.0,
        },
        "room_url": room_url,
        "match_id": match_id,
    }


def send(device_token, environment, topic, payload, ttl_seconds, collapse_id):
    """Gibt (status_code, reason) zurück. 410/400 BadDeviceToken heißen:
    Gerät abmelden. Wirft nie — der Match-Ablauf darf nicht abbrechen."""
    if not configured():
        return None, "not_configured"
    try:
        import httpx
    except ImportError:
        return None, "httpx_missing"
    host = APNS_HOSTS.get(environment, APNS_HOSTS["production"])
    headers = {
        "authorization": f"bearer {_current_jwt()}",
        "apns-push-type": "alert",
        "apns-priority": "10",
        "apns-topic": topic or DEFAULT_TOPIC,
        "apns-expiration": str(int(time.time()) + int(ttl_seconds)),
        "apns-collapse-id": collapse_id[:64],
    }
    try:
        with httpx.Client(http2=True, timeout=10) as client:
            r = client.post(f"{host}/3/device/{device_token}", headers=headers, json=payload)
        reason = ""
        if r.status_code != 200:
            try:
                reason = r.json().get("reason", "")
            except ValueError:
                reason = r.text[:100]
        return r.status_code, reason
    except Exception as exc:  # Netzfehler
        return None, f"error:{type(exc).__name__}"


def is_dead_token(status, reason):
    return status == 410 or (status == 400 and reason in ("BadDeviceToken", "DeviceTokenNotForTopic"))
