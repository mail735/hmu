# HMU-Protokoll „Marken und Attrappen“ – Entwurf v0.1

Status: Entwurf, nicht implementiert, nicht begutachtet. Lizenz: CC BY 4.0.

## 1. Ziel

Zwei gekoppelte Geräte sollen erfahren, dass sie gleichzeitig frei sind. Der Relay soll dabei nur Treffer sehen, nicht, welches Gerät allein frei ist, und keinen Verlauf speichern.

## 2. Koppeln

1. Gerät A zeigt einen QR-Code mit einem öffentlichen Schlüssel (X25519) und einem Einmal-Code.
2. Gerät B scannt, beide leiten per X25519 + HKDF-SHA256 einen Paar-Schlüssel `K` ab. Der Relay sieht `K` nie.
3. Beide speichern `K` lokal; aus `K` wird eine Paar-Kennung `P = HMAC(K, "pair-id")` abgeleitet, unter der der Relay Push-Adressen zuordnet.

## 3. Zeitfenster und Marke

1. Zeit wird in Fenster der Länge `W` (Vorschlag 300 s) geteilt; `t = floor(unix_time / W)`.
2. Freies Gerät sendet je Fenster `M = HMAC-SHA256(K, "free" ‖ t)`, gekürzt auf 16 Byte.
3. Nicht freies Gerät sendet je Fenster 16 zufällige Byte (Attrappe).
4. Jedes Gerät sendet in jedem Fenster genau eine Nachricht, egal ob frei oder nicht.

## 4. Abgleich im Relay

1. Der Relay hält je Fenster eine Menge empfangener Werte, ohne Absender zu speichern, außer der Push-Adresse für das Wecken.
2. Kommen zwei gleiche Werte an, weckt er beide zugehörigen Geräte per Push und verwirft die Werte.
3. Nach Ablauf des Fensters plus Toleranz löscht er alles.

## 5. Was der Relay erfährt (Bedrohungsmodell, Skizze)

1. Bei einem Treffer: dass zwei bestimmte Push-Adressen im Fenster `t` zusammenpassen.
2. Welche Geräte teilnehmen und wann sie senden (alle senden immer, darum kein Frei-Signal).
3. Netzdaten (IP).
4. Offen: Zuordnung Nachricht → Gerät ohne Absenderkennung (z. B. über die Push-Adresse in der Nachricht oder getrennte Kanäle), Uhren-Abweichung, Wiedereinspielen alter Marken, Missbrauch durch Massenanfragen.

## 6. Offene Fragen

1. Fensterlänge vs. Akku und Push-Kosten.
2. Kreise (bis 7 Personen): ein Schlüssel je Paar oder je Kreis?
3. Wie viel davon ist im Push-Weg von Apple und Google sichtbar?
