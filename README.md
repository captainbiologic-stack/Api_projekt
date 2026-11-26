# Rocket League — Ballchasing Viewer

Eine Desktop-Anwendung in Python (Tkinter), mit der Rocket-League-Replays über die öffentliche API von [ballchasing.com](https://ballchasing.com/) gesucht, gefiltert und ausgewertet werden können.

## Funktionen

- **Replay-Suche & Filter:** Replays nach Playlist (1v1, 2v2, 3v3, Tournaments, Casual, Extra Modes) und nach Spielernamen durchsuchen.
- **Übersichtliche Match-Liste:** Anzeige von Datum, Playlist, Match-Titel/Spielern, Endergebnis (Blue vs. Orange) und Arena.
- **Detailansicht & Scoreboard:**
  - Spielstand-Anzeige im Rocket-League-Design (Blau vs. Orange)
  - Generierte Arena-Karte im Team-Farbverlauf (über Pillow)
  - Detaillierte Spieler-Statistiken für beide Teams (Punkte, Tore, Vorlagen, Paraden, Schüsse)
- **Flüssige Oberfläche:** API-Abfragen laufen asynchron in Hintergrund-Threads, damit die GUI beim Laden nicht einfriert.

## Voraussetzungen & Installation

1. **Python 3** muss installiert sein.
2. Benötigte Bibliotheken installieren:
   ```bash
   pip install requests pillow
