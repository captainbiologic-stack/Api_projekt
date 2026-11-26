"""
ballchasing_viewer.py  -  Rocket League Replay Viewer (alles in einer Datei)

Starten:  python ballchasing_viewer.py
Bilder:   pip install pillow   (optional - zeigt Map-Vorschauen an)
OBEN:  dein API-Teil  -> get_replays(), get_replay_details()
UNTEN: die GUI        -> Rocket-League-Design (Blau / Orange / Dark-UI)
"""
import io
import queue
import threading
import urllib.request
import tkinter as tk
from datetime import datetime
from tkinter import ttk, messagebox

import requests


# =============================================================================
# API-TEIL
# =============================================================================

BASE_URL = "https://ballchasing.com/api"          # Basis-Adresse der Ballchasing-API
API_KEY = "r0vGnGYrF0fNtDDJYhw3uW3nw9zV9YOhiCmCy0v6"           #persönlicher Key (von ballchasing.com/upload)
HEADERS = {"Authorization": API_KEY}              # Ausweis für die API (wird bei jeder Anfrage mitgeschickt)


def get_replays(playlist="", player_name="", count=25):
    # --> Sucht nach Replays auf ballchasing.com (z.B. https://ballchasing.com/api/replays?count=25)
    url = f"{BASE_URL}/replays"

    # Suchfilter zusammenbauen (URL-Parameter)
    params = {"count": count}                     # Wie viele Replays maximal geladen werden sollen
    if playlist:                                  # Falls eine Playlist gewählt wurde (z.B. "ranked-doubles")
        params["playlist"] = playlist
    if player_name:                               # Falls ein Spielername eingegeben wurde
        params["player-name"] = player_name

    # Anfrage an die API senden (inkl. API-Key im Header und Filter-Parametern)
    response = requests.get(url, headers=HEADERS, params=params, timeout=10)
    response.raise_for_status()                   # --> Bricht mit Fehler ab, wenn API-Key falsch ist oder Server streikt

    # Antwort von JSON in ein Python-Dictionary umwandeln
    data = response.json()
    return data.get("list", [])                   # --> Nur die Liste der gefundenen Replays zurückgeben


def get_replay_details(replay_id):
    # --> Lädt alle Details & Spieler-Stats zu einem bestimmten Replay über dessen ID
    url = f"{BASE_URL}/replays/{replay_id}"

    # Anfrage an die API senden
    response = requests.get(url, headers=HEADERS, timeout=10)
    response.raise_for_status()                   # --> Fehler, falls das Replay nicht existiert oder nicht öffentlich ist

    # Antwort als JSON-Dictionary zurückgeben (enthält Tore, Punkte, Boost-Stats usw.)
    data = response.json()
    return data

# =============================================================================
#  GUI 
# =============================================================================

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


PLAYLISTS = {
    "Alle Playlists": "",
    "Ranked 1v1 (Duel)": "ranked-duels",
    "Ranked 2v2 (Doubles)": "ranked-doubles",
    "Ranked 3v3 (Standard)": "ranked-standard",
    "Tournaments": "tournament",
    "Casual 2v2": "unranked-doubles",
    "Casual 3v3": "unranked-standard",
    "Hoops": "ranked-hoops",
    "Rumble": "ranked-rumble",
}

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]

# Rocket League Farbpalette
BG = "#0d131f"           # Tiefes Nachtblau
PANEL = "#151e30"        # Karten-Hintergrund
FIELD = "#1e2b45"        # Eingabefelder & Header
FG = "#f0f4f8"           # Helle Schrift
MUTED = "#8799b5"        # Gedimmte Info-Schrift
BLUE_TEAM = "#00a8ff"    # Rocket League Blau
ORANGE_TEAM = "#ff7b00"  # Rocket League Orange (Akzentfarbe)
ORANGE_HOVER = "#ff9533"
HIGHLIGHT = "#ffffff"

MAP_SIZE = (220, 124)


class BallchasingViewer(tk.Tk):  # pylint: disable=too-many-instance-attributes
    """Hauptfenster des Rocket League Ballchasing Viewers."""

    def __init__(self):
        super().__init__()
        self.title("Rocket League — Ballchasing Viewer")
        self.geometry("1200x700")
        self.minsize(950, 540)
        self.configure(bg=BG)

        self.replays = []
        self.selected_id = None
        self.img_cache = {}
        self.current_photo = None
        self._empty = tk.PhotoImage(width=1, height=1)
        self._jobs = queue.Queue()

        self._setup_style()
        self._build_top_bar()
        self._build_status_bar()
        self._build_main_area()
        self._clear_details()

        self.after(100, self._poll_jobs)
        self.after(200, self.load_replays)

    # ------------------------------------------------------------- styling
    def _setup_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, fieldbackground=FIELD,
                    font=("Segoe UI", 10))
        s.configure("TFrame", background=BG)
        s.configure("Panel.TFrame", background=PANEL)
        s.configure("TLabel", background=BG, foreground=FG)
        s.configure("Panel.TLabel", background=PANEL, foreground=FG)
        s.configure("Muted.TLabel", background=PANEL, foreground=MUTED)
        s.configure("Header.TLabel", background=BG, foreground=HIGHLIGHT,
                    font=("Segoe UI", 16, "bold"))
        s.configure("HeaderAccent.TLabel", background=BG, foreground=ORANGE_TEAM,
                    font=("Segoe UI", 16, "bold"))
        s.configure("Title.TLabel", background=PANEL, foreground=HIGHLIGHT,
                    font=("Segoe UI", 13, "bold"))
        s.configure("BlueScore.TLabel", background=PANEL, foreground=BLUE_TEAM,
                    font=("Segoe UI", 32, "bold"))
        s.configure("OrangeScore.TLabel", background=PANEL, foreground=ORANGE_TEAM,
                    font=("Segoe UI", 32, "bold"))
        s.configure("Dash.TLabel", background=PANEL, foreground=MUTED,
                    font=("Segoe UI", 26, "bold"))
        s.configure("Status.TLabel", background=PANEL, foreground=MUTED,
                    padding=(12, 5))

        # Orange Boost-Button
        s.configure("Accent.TButton", background=ORANGE_TEAM, foreground="#0d131f",
                    borderwidth=0, padding=(16, 6), font=("Segoe UI", 10, "bold"))
        s.map("Accent.TButton",
              background=[("disabled", "#5c3b1e"), ("active", ORANGE_HOVER)])

        # Inputs & Dropdowns
        s.configure("TCombobox", fieldbackground=FIELD, background=FIELD,
                    foreground=FG, arrowcolor=BLUE_TEAM, padding=5)
        s.map("TCombobox", fieldbackground=[("readonly", FIELD)],
              foreground=[("readonly", FG)])
        self.option_add("*TCombobox*Listbox.background", FIELD)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", BLUE_TEAM)

        s.configure("TEntry", fieldbackground=FIELD, foreground=FG,
                    insertcolor=HIGHLIGHT, borderwidth=0, padding=5)

        # Tabelle (Treeview)
        s.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=FG, rowheight=30, borderwidth=0)
        s.map("Treeview", background=[("selected", BLUE_TEAM)],
              foreground=[("selected", "#0d131f")])
        s.configure("Treeview.Heading", background=FIELD, foreground=BLUE_TEAM,
                    font=("Segoe UI", 10, "bold"), borderwidth=0)
        s.map("Treeview.Heading", background=[("active", FIELD)])

    # ------------------------------------------------------------- layout
    def _build_top_bar(self):
        top_bar = ttk.Frame(self, padding=(16, 14))
        top_bar.pack(fill="x")

        # Zweifarbiger Titel (Blau / Orange)
        ttk.Label(top_bar, text="ROCKET", style="Header.TLabel").pack(side="left")
        ttk.Label(top_bar, text="BALLCHASING", style="HeaderAccent.TLabel").pack(
            side="left", padx=(4, 24))

        ttk.Label(top_bar, text="Playlist:").pack(side="left", padx=(0, 6))
        self.playlist_var = tk.StringVar(value="Alle Playlists")
        playlist_box = ttk.Combobox(top_bar, textvariable=self.playlist_var,
                                    values=list(PLAYLISTS), state="readonly", width=21)
        playlist_box.pack(side="left")
        playlist_box.bind("<<ComboboxSelected>>", lambda e: self.load_replays())

        ttk.Label(top_bar, text="Spieler:").pack(side="left", padx=(16, 6))
        self.player_var = tk.StringVar()
        player_entry = ttk.Entry(top_bar, textvariable=self.player_var, width=18)
        player_entry.pack(side="left")
        player_entry.bind("<Return>", lambda e: self.load_replays())

        self.load_btn = ttk.Button(top_bar, text="SUCHEN / REFRESH",
                                   style="Accent.TButton", command=self.load_replays)
        self.load_btn.pack(side="left", padx=(18, 0))

    def _build_main_area(self):
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        self.after(50, lambda: paned.sashpos(0, int(self.winfo_width() * 0.56)))

        # Links: Replay-Liste
        left = ttk.Frame(paned, style="Panel.TFrame")
        self.tree = ttk.Treeview(
            left,
            columns=("date", "playlist", "match", "score", "map"),
            show="headings",
            selectmode="browse"
        )
        cols = [
            ("date", "Datum", 115, False, "w"),
            ("playlist", "Playlist", 130, False, "w"),
            ("match", "Match / Titel", 210, True, "w"),
            ("score", "Score (B:O)", 85, False, "center"),
            ("map", "Arena", 120, False, "w"),
        ]
        for col, text, width, stretch, anchor in cols:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, minwidth=40, stretch=stretch, anchor=anchor)

        scroll = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        paned.add(left, weight=3)

        # Rechts: Match-Details & Scoreboard
        right = ttk.Frame(paned, style="Panel.TFrame", padding=18)

        # Map-Bild + Score-Anzeige oben
        header_box = ttk.Frame(right, style="Panel.TFrame")
        header_box.pack(fill="x")

        self.map_label = tk.Label(header_box, bg=FIELD, fg=MUTED, image=self._empty,
                                  compound="center", width=MAP_SIZE[0], height=MAP_SIZE[1],
                                  font=("Segoe UI", 9, "bold"))
        self.map_label.pack(side="left")

        score_box = ttk.Frame(header_box, style="Panel.TFrame")
        score_box.pack(side="left", fill="both", expand=True, padx=(16, 0))

        team_tags = ttk.Frame(score_box, style="Panel.TFrame")
        team_tags.pack(fill="x", pady=(8, 0))
        tk.Label(team_tags, text="BLUE", bg=PANEL, fg=BLUE_TEAM,
                 font=("Segoe UI", 10, "bold")).pack(side="left", expand=True)
        tk.Label(team_tags, text="ORANGE", bg=PANEL, fg=ORANGE_TEAM,
                 font=("Segoe UI", 10, "bold")).pack(side="right", expand=True)

        scores = ttk.Frame(score_box, style="Panel.TFrame")
        scores.pack(expand=True)
        self.blue_score = ttk.Label(scores, text="-", style="BlueScore.TLabel")
        self.blue_score.pack(side="left")
        ttk.Label(scores, text=" : ", style="Dash.TLabel").pack(side="left")
        self.orange_score = ttk.Label(scores, text="-", style="OrangeScore.TLabel")
        self.orange_score.pack(side="left")

        # Titel & Meta-Infos
        self.title_label = ttk.Label(right, style="Title.TLabel",
                                     wraplength=440, justify="left")
        self.title_label.pack(fill="x", pady=(16, 4))
        self.meta_label = ttk.Label(right, style="Muted.TLabel",
                                    wraplength=440, justify="left")
        self.meta_label.pack(fill="x", pady=(0, 10))

        # Scoreboard / Spieler-Stats
        self.detail_text = tk.Text(right, wrap="word", bg=FIELD, fg=FG,
                                   relief="flat", font=("Consolas", 10),
                                   highlightthickness=0, padx=12, pady=12)
        self.detail_text.pack(fill="both", expand=True)
        paned.add(right, weight=2)

    def _build_status_bar(self):
        self.status_var = tk.StringVar(value="Bereit...")
        ttk.Label(self, textvariable=self.status_var, style="Status.TLabel",
                  anchor="w").pack(fill="x", side="bottom")

    # ------------------------------------------------------------- background jobs
    def _run_in_background(self, func, callback, *args):
        def worker():
            try:
                self._jobs.put((callback, func(*args), None))
            except Exception as e:  # pylint: disable=broad-exception-caught
                self._jobs.put((callback, None, e))
        threading.Thread(target=worker, daemon=True).start()

    def _poll_jobs(self):
        while not self._jobs.empty():
            callback, result, error = self._jobs.get_nowait()
            callback(result, error)
        self.after(100, self._poll_jobs)

    # ------------------------------------------------------------- loading
    def load_replays(self):
        if API_KEY == "DEIN_API_KEY_HIER_EINFUEGEN" or not API_KEY.strip():
            self.status_var.set("Fehler: Bitte trage oben deinen ballchasing.com API-Key ein!")
            messagebox.showwarning("API-Key fehlt",
                                   "Bitte trage oben im Code bei API_KEY deinen Key von "
                                   "ballchasing.com ein.")
            return

        playlist = PLAYLISTS[self.playlist_var.get()]
        player = self.player_var.get().strip()
        self.load_btn.state(["disabled"])
        self.status_var.set("Lade Replays von ballchasing.com...")

        self._run_in_background(get_replays, self._on_replays, playlist, player, 30)

    def _on_replays(self, replays, error):
        self.load_btn.state(["!disabled"])
        if error:
            self.status_var.set(f"Fehler: {error}")
            messagebox.showerror("API-Fehler", str(error))
            return

        self.replays = list(replays or [])
        self.tree.delete(*self.tree.get_children())

        for i, r in enumerate(self.replays):
            blue = r.get("blue", {}).get("goals", 0)
            orange = r.get("orange", {}).get("goals", 0)
            title = r.get("title") or _team_names(r)
            self.tree.insert("", "end", iid=str(i), values=(
                _format_date(r.get("date")),
                r.get("playlist_name") or r.get("playlist_id", "-"),
                title,
                f"{blue} : {orange}",
                r.get("map_name", "-"),
            ))

        self.status_var.set(f"{len(self.replays)} Replays geladen  |  Daten: ballchasing.com")
        if self.replays:
            self.tree.selection_set("0")
            self.tree.focus("0")

    def _on_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            self._clear_details()
            return
        replay = self.replays[int(sel[0])]
        self.selected_id = replay["id"]
        self._show_basic_details(replay)
        self._run_in_background(get_replay_details, self._on_details, replay["id"])

    # ------------------------------------------------------------- details
    def _clear_details(self):
        self.title_label.config(text="Kein Replay ausgewählt")
        self.meta_label.config(text="")
        self.blue_score.config(text="-")
        self.orange_score.config(text="-")
        self.map_label.config(image=self._empty, text="ARENA")
        self._set_text("")

    def _show_basic_details(self, r):
        blue = r.get("blue", {}).get("goals", 0)
        orange = r.get("orange", {}).get("goals", 0)
        self.blue_score.config(text=str(blue))
        self.orange_score.config(text=str(orange))
        self.title_label.config(text=r.get("title") or _team_names(r))

        duration = _format_duration(r.get("duration", 0))
        overtime = " (Overtime)" if r.get("overtime") else ""
        self.meta_label.config(
            text=f"{r.get('playlist_name', '-')}  |  {r.get('map_name', '-')}  |  "
                 f"Dauer: {duration}{overtime}"
        )
        self._set_text("Lade detaillierte Spieler-Statistiken...")
        self._load_map_image(r.get("map_code"))

    def _on_details(self, data, error):
        if error or not data or data.get("id") != self.selected_id:
            if error:
                self._set_text(f"Details konnten nicht geladen werden:\n{error}")
            return

        lines = []
        for side, label in (("blue", "BLUE TEAM"), ("orange", "ORANGE TEAM")):
            team = data.get(side, {})
            lines.append(f"=== {label} ({team.get('goals', 0)} Tore) ===")
            lines.append(f"{'Spieler':<18} {'Pkt':>5} {'Tore':>4} {'Vorl':>4} {'Par':>4} {'Sch':>4}")
            lines.append("-" * 46)
            for p in team.get("players", []):
                core = p.get("stats", {}).get("core", {})
                name = (p.get("name") or "Unbekannt")[:17]
                lines.append(
                    f"{name:<18} {core.get('score', 0):>5} {core.get('goals', 0):>4} "
                    f"{core.get('assists', 0):>4} {core.get('saves', 0):>4} "
                    f"{core.get('shots', 0):>4}"
                )
            lines.append("")

        self._set_text("\n".join(lines))

    def _load_map_image(self, map_code):
        self.current_photo = None
        self.map_label.config(image=self._empty, text=(map_code or "ARENA").upper())
        if not map_code or not HAS_PIL:
            return
        url = f"https://ballchasing.com/static/maps/{map_code.lower()}.jpg"
        if url in self.img_cache:
            self._put_image(self.img_cache[url])
        else:
            rid = self.selected_id
            self._run_in_background(_download_image,
                                    lambda res, err: self._on_image(rid, url, res, err), url)

    def _on_image(self, rid, url, img, error):
        self.img_cache[url] = img
        if not error and rid == self.selected_id:
            self._put_image(img)

    def _put_image(self, img):
        if img is None:
            return
        self.current_photo = ImageTk.PhotoImage(img)
        self.map_label.config(image=self.current_photo, text="")

    def _set_text(self, text):
        self.detail_text.config(state="normal")
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", text)
        self.detail_text.config(state="disabled")


# ----------------------------------------------------------------- helpers
def _team_names(replay):
    b_players = [p.get("name", "?") for p in replay.get("blue", {}).get("players", [])]
    o_players = [p.get("name", "?") for p in replay.get("orange", {}).get("players", [])]
    b_str = ", ".join(b_players) or "Blue"
    o_str = ", ".join(o_players) or "Orange"
    return f"{b_str}  vs.  {o_str}"


def _format_date(iso_str):
    if not iso_str:
        return "-"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return f"{WEEKDAYS[dt.weekday()]} {dt:%d.%m. %H:%M}"
    except ValueError:
        return iso_str[:16]


def _format_duration(seconds):
    mins, secs = divmod(int(seconds), 60)
    return f"{mins}:{secs:02d}"


def _download_image(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "BallchasingViewer/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            img = Image.open(io.BytesIO(resp.read()))
            img.load()
            img = img.convert("RGB")
            img.thumbnail(MAP_SIZE)
            return img
    except Exception:  # pylint: disable=broad-exception-caught
        return None


if __name__ == "__main__":
    BallchasingViewer().mainloop()