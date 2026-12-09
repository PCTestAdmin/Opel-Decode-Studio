# Legacy offline edition

## Legacy offline edition (v1.0)

# Opel Decode Studio 1.0

Offline-Datenlabor für Opel-Enthusiasten und Automotive-Entwickler. Eine eigenständige HTML-Datei ohne externe Abhängigkeiten.

## Start

`index.html` herunterladen und in einem aktuellen Browser öffnen. Alternativ im Projektordner `python -m http.server 8000` ausführen und localhost:8000 öffnen. SHA-256 benötigt Web Crypto in einem unterstützten sicheren Browser-Kontext. Es gibt keinen Server, keinen Upload von Fahrzeugdaten und keine Live-Verbindung.

## Module und Beispiele

| Modul | Beispiel | Erwartetes Ergebnis |
|---|---|---|
| ECN | ECN 030101 | P0301, Suffix 01 |
| DTC | C1 23 | U0123 |
| FIN | 1M8GDM9AXKP042788 (generischer Testvektor) | Prüfziffer X stimmt |
| OBD | 41 0C 1A F8 | 1726 1/min |
| OBD | 41 05 7B | 83 °C |
| OBD | 41 42 36 B0 | 14 V |
| DTC CAN | 43 02 03 01 C1 23 | P0301, U0123 |
| UDS | 59 02 FF 12 34 56 09 | Roh-DTC 12 34 56, failed + confirmed |
| CAN | (1.000) can0 7E8#04410C1AF8000000 | 1726 1/min |

- **ECN/DTC:** Batch-Eingabe, zwei DTC-Hexbytes, 17 ausgewählte generische Beschreibungen; unbekannte Codes bleiben unbekannt. ECN-Pedaltest-Format ausgewählter älterer Opel. Suffix bleibt roh.
- **FIN:** Formatprüfung, ausgewählte historische Opel-WMI, VIN-Struktur, rechnerische Prüfziffer. Kein Modell-, Motor-, Baujahr- oder Ausstattungslookup. Ältere europäische VIN können abweichen; kein Echtheitsnachweis.
- **OBD/UDS:** 19 generische Mode-01-PIDs, DTC-Listen (CAN mit Zählbyte / Legacy ohne Zählbyte), Mode-09-FIN, UDS-59-02-Statusflags unter Berücksichtigung der Availability-Maske. Unbekannte Nutzdaten werden roh angezeigt.
- **CAN/ISO-TP:** candump-Kompaktformat, klassische CAN-Frames mit normaler Adressierung; Standardantwort-IDs 7E8–7EF und erweiterte Antwort-IDs 18DAF1xx. Andere IDs werden nur gezählt. Reassembly mit Sequenzprüfung je Interface und CAN-ID; keine Zeitüberschreitungsprüfung. Keine CAN-FD-, Extended-Addressing- oder proprietäre Signaldecoder-Unterstützung. Messwertdiagramm nach ID/PID; Zeitschiene nur bei monotonen Zeitstempeln. Loglimit 2 Mio. Zeichen; Tabelle zeigt bis zu 300 Antworten, JSON enthält alle dekodierten Antworten; Fehlermeldungen auf 200 begrenzt.
- **Binary Lab:** bis zu 32 MiB je Datei, SHA-256 (wenn verfügbar), Shannon-Entropie, Byteverteilung (00/FF/verschiedene Werte), Hex-/ASCII-Ansicht und Vergleich gleicher Dateioffsets einschließlich Längenunterschieden. Kein Alignment verschobener Daten, keine Firmware- oder Kennfeld-Erkennung, keine Schreibfunktionen.

Alle Module arbeiten lokal. JSON-Export des letzten Ergebnisses kann FIN oder andere private Daten enthalten; vor dem Teilen prüfen.

## Tests

Mit installiertem Node.js: `node test.cjs`. Die Tests extrahieren die reine Decoder-Kernfunktion aus index.html. 28 Assertions wurden bei Erstellung ausgeführt. Die UI wurde nicht in einem realen Browser oder mit Fahrzeughardware getestet.

## Referenzen

- OBD-II PID-Formeln und DTC-Struktur: https://icanhack.nl/knowledge-base/diagnostics/obd-ii/
- CAN-DTC-Zählbyte: https://phprell.github.io/obd-diag/api/protocol.html
- ECN-Pedaltest-Beispiel: https://www.motor-talk.de/forum/faq-fehlercode-auslesen-t3767842.html
- FIN-Struktur: https://eur-lex.europa.eu/eli/reg_impl/2021/535/oj/eng
- Historische WMI-Zuordnungen: https://vehiclesdb.com/vin-decoder/opel

Unabhängiges Projekt, nicht mit Opel oder Stellantis verbunden. Keine Herstellerdiagnose, keine Sicherheitsfreigabe und kein Ersatz für eine Werkstatt. Fehlercodes allein belegen keinen Bauteildefekt.
