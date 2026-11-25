"""LiveKit-Zugangstoken für HMU (20.11.2026), nur Standardbibliothek.

Ein LiveKit-Token ist ein JWT (HS256), signiert mit dem API-Secret des
eigenen LiveKit-Servers. Es erlaubt genau EINEM Paar-Mitglied, genau EINEN
Raum zu betreten (Raumname = Slug des Treffers, z. B. „ks-1a2b3c4d5e6f“).

Konfiguration (Umgebung des Relays):
    KS_LIVEKIT_URL         ws(s)://… des LiveKit-Servers (ohne: Funktion aus)
    KS_LIVEKIT_KEYS_FILE   Datei mit LIVEKIT_API_KEY=… / LIVEKIT_API_SECRET=…
    (oder KS_LIVEKIT_API_KEY + KS_LIVEKIT_API_SECRET direkt)
"""

import base64
import hashlib
import hmac
import json
import os
import time


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def load_config():
    url = os.environ.get("KS_LIVEKIT_URL", "").strip()
    key = os.environ.get("KS_LIVEKIT_API_KEY")
    secret = os.environ.get("KS_LIVEKIT_API_SECRET")
    path = os.environ.get("KS_LIVEKIT_KEYS_FILE")
    if path and os.path.exists(path) and not (key and secret):
        for line in open(path):
            k, _, v = line.strip().partition("=")
            if k == "LIVEKIT_API_KEY":
                key = v
            elif k == "LIVEKIT_API_SECRET":
                secret = v
    if url and key and secret:
        return {"url": url, "key": key, "secret": secret}
    return None


def make_token(cfg, room: str, identity: str, name: str = "", ttl_seconds: int = 15 * 60) -> str:
    now = int(time.time())
    claims = {
        "iss": cfg["key"],
        "sub": identity,
        "nbf": now - 10,
        "exp": now + ttl_seconds,
        "name": name or identity,
        "video": {
            "room": room,
            "roomJoin": True,
            "canPublish": True,
            "canSubscribe": True,
            "canPublishData": True,
        },
    }
    header = {"alg": "HS256", "typ": "JWT"}
    signing_input = _b64(json.dumps(header, separators=(",", ":")).encode()) + "." + \
        _b64(json.dumps(claims, separators=(",", ":")).encode())
    sig = hmac.new(cfg["secret"].encode(), signing_input.encode(), hashlib.sha256).digest()
    return signing_input + "." + _b64(sig)


def room_from_url(room_url: str) -> str:
    """Raumname aus der Treffer-Adresse (letzter Pfadteil, z. B. ks-…)."""
    return room_url.rstrip("/").rsplit("/", 1)[-1]


def identity_for(pair_id: str, token: str) -> str:
    """Stabile, nicht rückrechenbare Kennung je Person und Paar (kein Token im Raum)."""
    return "p-" + hashlib.sha256(f"{pair_id}:{token}".encode()).hexdigest()[:12]
