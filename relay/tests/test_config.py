"""config.json nennt den Host des Jitsi-Raums für den Datenschutztext."""
import server


def test_room_host_default(client):
    assert client.get("/config.json").get_json()["room_host"] == "meet.ffmuc.net"


def test_room_host_follows_room_base(client, monkeypatch):
    monkeypatch.setattr(server, "ROOM_BASE", "https://jitsi.example.org")
    assert client.get("/config.json").get_json()["room_host"] == "jitsi.example.org"
