import tkinter as tk
from tkinter import ttk
from tkinter import messagebox, filedialog
import customtkinter as ctk
import os
import time
from datetime import datetime
import webbrowser
import sqlite3
import sys
import socket
import json
import shutil
import threading
import urllib.request
import re
try:
    import winreg
except ImportError:
    winreg = None

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Port used for the command line to talk to the GUI
IPC_PORT = 54321
VERSION = "v2.0.0"

# Set modern theme globally
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# --- Neon palette, every color is (light mode, dark mode) ---
BG = ("#e8eaf6", "#090a14")
PANEL = ("#ffffff", "#11132a")
FIELD = ("#f2f3fb", "#1a1d3a")
LINE = ("#b9bee0", "#2e3366")
TEXT = ("#15172e", "#e8eaff")
MUTED = ("#5d6288", "#8a90c0")
CYAN = ("#006a86", "#00e5ff")
PINK = ("#b3136b", "#ff2e97")
GREEN = ("#0b7a3b", "#2bff88")
RED = ("#c01f35", "#ff4d5e")
SELECT = ("#b5e6f3", "#0d4f6b")

FONT = "Bahnschrift"
MONO = "Consolas"

# Button styles; a plain CTkButton is cyan through the theme below
BTN_GREEN = dict(fg_color=("#e2f6ea", "#0c2a22"), hover_color=("#bfe9cf", "#124a36"), border_color=GREEN,
                 text_color=GREEN)
BTN_RED = dict(fg_color=("#fbe6e9", "#2c1020"), hover_color=("#f5c6cd", "#521a30"), border_color=RED, text_color=RED)
BTN_GREY = dict(fg_color=FIELD, hover_color=("#d9dcf0", "#2a2f5a"), border_color=MUTED, text_color=MUTED)
BTN_PINK = dict(fg_color=("#fbe4f0", "#2b0d2a"), hover_color=("#f5c3de", "#541645"), border_color=PINK,
                text_color=PINK)

for widget, colors in {
    "CTk": dict(fg_color=BG),
    "CTkToplevel": dict(fg_color=BG),
    "CTkFrame": dict(corner_radius=4, fg_color=PANEL, top_fg_color=PANEL, border_color=LINE),
    "CTkButton": dict(corner_radius=3, border_width=2, fg_color=("#e0f3f8", "#0b2438"),
                      hover_color=("#b5e6f3", "#0f4560"), border_color=CYAN, text_color=CYAN),
    "CTkLabel": dict(text_color=TEXT),
    "CTkEntry": dict(corner_radius=3, fg_color=FIELD, border_color=LINE, text_color=TEXT,
                     placeholder_text_color=MUTED),
    "CTkCheckBox": dict(corner_radius=3, border_width=2, fg_color=CYAN, hover_color=PINK, border_color=MUTED,
                        checkmark_color=BG, text_color=TEXT),
    "CTkSwitch": dict(fg_color=LINE, progress_color=CYAN, button_color=TEXT, button_hover_color=PINK,
                      text_color=TEXT),
    "CTkOptionMenu": dict(corner_radius=3, fg_color=FIELD, button_color=LINE, button_hover_color=CYAN,
                          text_color=TEXT),
    "CTkComboBox": dict(corner_radius=3, fg_color=FIELD, border_color=LINE, button_color=LINE,
                        button_hover_color=CYAN, text_color=TEXT),
    "CTkScrollbar": dict(button_color=LINE, button_hover_color=CYAN),
    "CTkSegmentedButton": dict(corner_radius=3, fg_color=FIELD, selected_color=SELECT, selected_hover_color=SELECT,
                               unselected_color=FIELD, unselected_hover_color=LINE, text_color=TEXT),
    "CTkTextbox": dict(corner_radius=3, border_width=1, fg_color=FIELD, border_color=LINE, text_color=TEXT,
                       scrollbar_button_color=LINE, scrollbar_button_hover_color=CYAN),
    "CTkScrollableFrame": dict(label_fg_color=PANEL),
    "DropdownMenu": dict(fg_color=PANEL, hover_color=SELECT, text_color=TEXT),
    "CTkFont": dict(family=FONT),
}.items():
    ctk.ThemeManager.theme[widget].update(colors)


def pick(color):
    """Current-mode value of a palette color, for plain tkinter widgets."""
    return color[1] if ctk.get_appearance_mode() == "Dark" else color[0]


def add_header(parent, text):
    bar = ctk.CTkFrame(parent, corner_radius=0)
    bar.pack(fill=tk.X)
    ctk.CTkFrame(bar, width=5, height=24, corner_radius=0, fg_color=PINK).pack(side=tk.LEFT, padx=(15, 10), pady=10)
    ctk.CTkLabel(bar, text=text.upper(), font=(FONT, 18, "bold")).pack(side=tk.LEFT, padx=(0, 15))
    ctk.CTkFrame(parent, height=2, corner_radius=0, fg_color=CYAN).pack(fill=tk.X)


class Game_Time_Manager:
    def __init__(self, root, initial_cmd=None):
        self.root = root
        self.root.title("Game Time Manager")
        self.root.geometry("1120x640")
        self.root.resizable(False, False)

        self.running = False
        self.start_time = 0
        self.elapsed_time = 0
        self.current_start_str = "--/--/---- --:--:--"
        self.current_end_str = "--/--/---- --:--:--"
        self.game_name_str = ""
        self.current_tags_str = ""
        self.steam_active_session_appid = None

        # --- Steam Auto-Detection State ---
        self.steam_detection_enabled = False
        self.steam_auto_track_mode = "prompt"
        self.steam_auto_stop = True
        self.last_detected_appid = 0
        self.steam_active_session_appid = None
        self.steam_dialog_active = False
        self.steam_tracker_dialog = None
        self.steam_name_cache = {}

        # --- Database Setup ---
        self.setup_database()
        self.load_steam_settings()
        self.load_steam_cache()

        # --- Header ---
        header = ctk.CTkFrame(root, corner_radius=0)
        header.pack(fill=tk.X)
        ctk.CTkFrame(header, width=6, height=34, corner_radius=0, fg_color=PINK).pack(side=tk.LEFT, padx=(20, 12),
                                                                                    pady=14)
        ctk.CTkLabel(header, text="GAME", font=(FONT, 26, "bold")).pack(side=tk.LEFT)
        ctk.CTkLabel(header, text="TIME", font=(FONT, 26, "bold"), text_color=CYAN).pack(side=tk.LEFT, padx=8)
        ctk.CTkLabel(header, text="MANAGER", font=(FONT, 26, "bold")).pack(side=tk.LEFT)
        self.version_label = ctk.CTkLabel(header, text=VERSION, font=(MONO, 12), text_color=PINK)
        self.version_label.pack(side=tk.LEFT, padx=12, pady=(10, 0))

        self.btn_settings = ctk.CTkButton(header, text="⚙ Settings", command=self.open_settings_dialog, width=95,
                                          height=34)
        self.btn_settings.pack(side=tk.RIGHT, padx=(5, 20))

        self.btn_stats = ctk.CTkButton(header, text="📊 Stats", command=self.open_stats_dialog, width=95, height=34)
        self.btn_stats.pack(side=tk.RIGHT, padx=5)

        self.btn_games = ctk.CTkButton(header, text="🎮 Games", command=self.open_games_dialog, width=95, height=34)
        self.btn_games.pack(side=tk.RIGHT, padx=5)

        self.btn_report = ctk.CTkButton(header, text="📋 Report", command=self.open_report_dialog, width=95, height=34)
        self.btn_report.pack(side=tk.RIGHT, padx=5)

        ctk.CTkFrame(root, height=2, corner_radius=0, fg_color=CYAN).pack(fill=tk.X)

        # --- Layout Frames ---
        self.main_container = ctk.CTkFrame(root, fg_color="transparent")
        self.main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        self.left_frame = ctk.CTkFrame(self.main_container, border_width=1)
        self.left_frame.pack(side=tk.LEFT, padx=(0, 20), fill=tk.Y)

        self.right_frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # --- Left Frame Widgets (Current Session) ---
        self.state_label = ctk.CTkLabel(self.left_frame, text="● STANDBY", font=(FONT, 13, "bold"), text_color=MUTED)
        self.state_label.pack(pady=(20, 10))

        self.timer_frame = ctk.CTkFrame(self.left_frame, fg_color=BG, border_width=2)
        self.timer_frame.pack(padx=20)
        self.time_label = ctk.CTkLabel(self.timer_frame, text="00:00:00.00", font=(MONO, 40, "bold"),
                                       text_color=MUTED)
        self.time_label.pack(padx=18, pady=18)

        self.game_name_label = ctk.CTkLabel(self.left_frame, text="", font=(FONT, 18, "bold"), text_color=CYAN,
                                            wraplength=270)
        self.game_name_label.pack(pady=(15, 0))

        self.tags_label = ctk.CTkLabel(self.left_frame, text="", font=(FONT, 12), text_color=PINK, wraplength=270)
        self.tags_label.pack(pady=(0, 5))

        self.start_timestamp_label = ctk.CTkLabel(self.left_frame, text=f"Started: {self.current_start_str}",
                                                  font=(MONO, 12), text_color=MUTED)
        self.start_timestamp_label.pack()

        self.end_timestamp_label = ctk.CTkLabel(self.left_frame, text=f"Ended: {self.current_end_str}",
                                                font=(MONO, 12), text_color=MUTED)
        self.end_timestamp_label.pack(pady=(0, 10))

        button_frame = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        button_frame.pack(fill=tk.X, padx=16, pady=10)
        button_frame.grid_columnconfigure((0, 1), weight=1, uniform="controls")

        big = dict(height=42, font=(FONT, 15, "bold"))
        self.btn_start = ctk.CTkButton(button_frame, text="START", command=self.start, **big, **BTN_GREEN)
        self.btn_start.grid(row=0, column=0, padx=4, pady=4, sticky="ew")

        self.btn_stop = ctk.CTkButton(button_frame, text="STOP", command=self.stop, **big, **BTN_RED)
        self.btn_stop.grid(row=0, column=1, padx=4, pady=4, sticky="ew")

        self.btn_save = ctk.CTkButton(button_frame, text="SAVE", command=self.save_to_table, **big)
        self.btn_save.grid(row=1, column=0, padx=4, pady=4, sticky="ew")

        self.btn_reset = ctk.CTkButton(button_frame, text="RESET", command=self.reset, **big, **BTN_GREY)
        self.btn_reset.grid(row=1, column=1, padx=4, pady=4, sticky="ew")

        self.pizza_btn = ctk.CTkButton(self.left_frame, text="🍕 Send pizza hawaii to Nicolaï", height=36,
                                       font=(FONT, 13, "bold"), command=self.order_pizza, **BTN_PINK)
        self.pizza_btn.pack(side=tk.BOTTOM, fill=tk.X, padx=20, pady=20)

        # --- Right Frame Widgets (Table & Export) ---
        ctk.CTkLabel(self.right_frame, text="HISTORY LOG", font=(FONT, 16, "bold")).pack(anchor="w", pady=(0, 8))

        # --- Treeview Base Styling ---
        style = ttk.Style()
        style.theme_use("default")
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure("Treeview", borderwidth=0, rowheight=32, font=(FONT, 12))
        style.configure("Treeview.Heading", borderwidth=0, relief="flat", padding=6, font=(FONT, 12, "bold"))
        self.apply_theme_to_legacy_widgets()

        # Packed before the table, so the table takes the space that is left
        self.status_label = ctk.CTkLabel(self.right_frame, text="", font=(FONT, 13), text_color=GREEN)
        self.status_label.pack(side=tk.BOTTOM)

        bottom_buttons_frame = ctk.CTkFrame(self.right_frame, fg_color="transparent")
        bottom_buttons_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(12, 4))
        bottom_buttons_frame.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="actions")

        self.btn_export = ctk.CTkButton(bottom_buttons_frame, text="Export", height=34, command=self.export_to_txt)
        self.btn_export.grid(row=0, column=0, padx=(0, 4), sticky="ew")

        self.btn_add_entry = ctk.CTkButton(bottom_buttons_frame, text="Add", height=34,
                                           command=lambda: self.open_entry_dialog(is_edit=False))
        self.btn_add_entry.grid(row=0, column=1, padx=4, sticky="ew")

        self.btn_edit_entry = ctk.CTkButton(bottom_buttons_frame, text="Edit", height=34,
                                            command=lambda: self.open_entry_dialog(is_edit=True))
        self.btn_edit_entry.grid(row=0, column=2, padx=4, sticky="ew")

        self.btn_delete_entry = ctk.CTkButton(bottom_buttons_frame, text="Delete", height=34,
                                              command=self.delete_entry, **BTN_RED)
        self.btn_delete_entry.grid(row=0, column=3, padx=(4, 0), sticky="ew")

        columns = ("game", "tags", "start", "end", "total")
        self.tree = ttk.Treeview(self.right_frame, columns=columns, show="headings", height=10)

        self.tree.heading("game", text="Game Name", anchor="w")
        self.tree.heading("tags", text="Tags", anchor="w")
        self.tree.heading("start", text="Start Time", anchor="w")
        self.tree.heading("end", text="End Time", anchor="w")
        self.tree.heading("total", text="Total Time", anchor="w")

        self.tree.column("game", width=140)
        self.tree.column("tags", width=130)
        self.tree.column("start", width=160)
        self.tree.column("end", width=160)
        self.tree.column("total", width=100)

        self.tree.pack(fill=tk.BOTH, expand=True)

        self.load_history()
        self.update_clock()

        # --- Local Server Setup (for CLI commands) ---
        self.setup_server()

        # --- Window Close Protocol ---
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # --- Check Backup Settings ---
        self.root.after(1000, self.check_backup_settings)

        # --- Start Steam Status Monitor ---
        self.root.after(2000, self.check_steam_status)

        if initial_cmd:
            self.root.after(100, lambda: self.process_command(initial_cmd))

    # --- Theme Adapting Function ---
    def apply_theme_to_legacy_widgets(self):
        style = ttk.Style()
        style.configure("Treeview", background=pick(PANEL), foreground=pick(TEXT), fieldbackground=pick(PANEL))
        style.map("Treeview", background=[("selected", pick(SELECT))], foreground=[("selected", pick(TEXT))])
        style.configure("Treeview.Heading", background=pick(FIELD), foreground=pick(CYAN))
        style.map("Treeview.Heading", background=[("active", pick(LINE))])

    def show_running(self, running):
        color = GREEN if running else MUTED
        self.state_label.configure(text="● TRACKING" if running else "● STANDBY", text_color=color)
        self.time_label.configure(text_color=color)
        self.timer_frame.configure(border_color=GREEN if running else LINE)

    # --- Database Functions ---
    def setup_database(self):
        db_path = os.path.join(BASE_DIR, "Game Time.db")
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        self.cursor.execute('''
                            CREATE TABLE IF NOT EXISTS history
                            (
                                id
                                INTEGER
                                PRIMARY
                                KEY
                                AUTOINCREMENT,
                                game_name
                                TEXT,
                                tags
                                TEXT,
                                start_time
                                TEXT,
                                end_time
                                TEXT,
                                total_time
                                TEXT
                            )
                            ''')

        self.cursor.execute('''
                            CREATE TABLE IF NOT EXISTS tags
                            (
                                id
                                INTEGER
                                PRIMARY
                                KEY
                                AUTOINCREMENT,
                                tag_name
                                TEXT
                                UNIQUE
                            )
                            ''')

        try:
            self.cursor.execute("ALTER TABLE history ADD COLUMN game_name TEXT")
        except sqlite3.OperationalError:
            pass

        try:
            self.cursor.execute("ALTER TABLE history ADD COLUMN tags TEXT")
        except sqlite3.OperationalError:
            pass

        self.cursor.execute('''
                            CREATE TABLE IF NOT EXISTS settings
                            (
                                key TEXT PRIMARY KEY,
                                value TEXT
                            )
                            ''')

        self.cursor.execute('''
                            CREATE TABLE IF NOT EXISTS dlcs
                            (
                                id INTEGER PRIMARY KEY AUTOINCREMENT,
                                game_name TEXT,
                                dlc_name TEXT,
                                UNIQUE(game_name, dlc_name)
                            )
                            ''')

        self.cursor.execute('''
                            CREATE TABLE IF NOT EXISTS steam_cache
                            (
                                appid INTEGER PRIMARY KEY,
                                game_name TEXT
                            )
                            ''')

        self.conn.commit()

    def check_backup_settings(self):
        self.cursor.execute("SELECT value FROM settings WHERE key = 'backup_interval'")
        row = self.cursor.fetchone()
        interval = row[0] if row else None

        if interval is None:
            self.prompt_backup_setup()
        elif interval != "none":
            self.check_and_perform_backup(interval)

    def prompt_backup_setup(self):
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Backup Setup")
        add_header(dialog, "Backup Setup")
        dialog.geometry("400x300")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="Database backup is not configured.\nWould you like to set it up now?",
                     font=(FONT, 14)).pack(pady=20, padx=20)

        def open_settings():
            dialog.destroy()
            self.open_settings_dialog(target_tab="Backup")

        def disable_backup():
            self.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('backup_interval', 'none')")
            self.conn.commit()
            dialog.destroy()

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(pady=20)

        ctk.CTkButton(btn_frame, text="Setup Backup", command=open_settings, **BTN_GREEN).pack(side=tk.LEFT, padx=5)
        ctk.CTkButton(btn_frame, text="Disable Backup", command=disable_backup, **BTN_GREY).pack(side=tk.LEFT, padx=5)

        self.center_dialog(dialog)

    def check_and_perform_backup(self, interval):
        self.cursor.execute("SELECT value FROM settings WHERE key = 'last_backup'")
        row = self.cursor.fetchone()
        last_backup_str = row[0] if row else None

        now = datetime.now()
        should_backup = False

        if not last_backup_str:
            should_backup = True
        else:
            last_backup = datetime.strptime(last_backup_str, "%Y-%m-%d %H:%M:%S")
            diff = now - last_backup

            if interval == "daily" and diff.days >= 1:
                should_backup = True
            elif interval == "weekly" and diff.days >= 7:
                should_backup = True
            elif interval == "monthly" and diff.days >= 30:
                should_backup = True

        if should_backup:
            self.perform_backup()

    def perform_backup(self):
        self.cursor.execute("SELECT value FROM settings WHERE key = 'backup_path'")
        row = self.cursor.fetchone()
        backup_dir = row[0] if row else None

        if not backup_dir or not os.path.exists(backup_dir):
            self.status_label.configure(text="Backup failed: Path not found.", text_color=RED)
            return

        db_path = os.path.join(BASE_DIR, "Game Time.db")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(backup_dir, f"GameTime_Backup_{timestamp}.db")

        try:
            shutil.copy2(db_path, backup_file)
            
            # --- Cleanup old backups ---
            self.cursor.execute("SELECT value FROM settings WHERE key = 'max_backups'")
            row = self.cursor.fetchone()
            max_backups = int(row[0]) if row and row[0].isdigit() else 5
            
            backups = [f for f in os.listdir(backup_dir) if f.startswith("GameTime_Backup_") and f.endswith(".db")]
            backups.sort()  # Sort by timestamp (filename)
            
            if len(backups) > max_backups:
                files_to_delete = backups[:-max_backups]
                for f in files_to_delete:
                    try:
                        os.remove(os.path.join(backup_dir, f))
                    except:
                        pass
            # ---------------------------

            self.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('last_backup', ?)",
                                (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
            self.conn.commit()
            self.status_label.configure(text=f"Backup successful!", text_color=GREEN)

            # Update label if settings dialog is open
            if hasattr(self, 'last_backup_label') and self.last_backup_label.winfo_exists():
                self.last_backup_label.configure(text=f"Last successful backup: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        except Exception as e:
            self.status_label.configure(text=f"Backup error: {str(e)}", text_color=RED)

    def import_backup(self):
        confirm = messagebox.askyesno("Confirm Import",
                                      "Warning: Importing a backup will overwrite your current history and settings.\n\nAre you sure you want to proceed?")
        if not confirm:
            return

        backup_file = filedialog.askopenfilename(title="Select Backup Database",
                                                 filetypes=[("Database files", "*.db")])
        if not backup_file:
            return

        try:
            # 1. Close current connection
            self.conn.close()

            # 2. Copy the backup file over the current database
            db_path = os.path.join(BASE_DIR, "Game Time.db")
            shutil.copy2(backup_file, db_path)

            # 3. Re-establish connection and re-setup
            self.setup_database()

            # 4. Refresh the history table in the UI
            self.load_history()

            messagebox.showinfo("Success", "Backup imported successfully!")
            self.status_label.configure(text="Backup imported successfully!", text_color=GREEN)
        except Exception as e:
            # Try to recover connection if possible
            self.setup_database()
            messagebox.showerror("Error", f"Failed to import backup: {str(e)}")
            self.status_label.configure(text="Import failed.", text_color=RED)

    def load_history(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        self.cursor.execute("SELECT id, game_name, tags, start_time, end_time, total_time FROM history ORDER BY id DESC")
        for row in self.cursor.fetchall():
            game = row[1] if row[1] is not None else ""
            tags = row[2] if row[2] is not None else ""
            self.tree.insert("", tk.END, iid=str(row[0]), values=(game, tags, row[3], row[4], row[5]))

    def get_all_tags(self):
        self.cursor.execute("SELECT tag_name FROM tags ORDER BY tag_name")
        return [row[0] for row in self.cursor.fetchall()]

    def get_all_games(self):
        self.cursor.execute(
            "SELECT DISTINCT game_name FROM history WHERE game_name IS NOT NULL AND game_name != '' ORDER BY game_name")
        return [row[0] for row in self.cursor.fetchall()]

    # --- Steam Integration Functions ---
    def load_steam_settings(self):
        try:
            self.cursor.execute("SELECT value FROM settings WHERE key = 'steam_detection'")
            row = self.cursor.fetchone()
            self.steam_detection_enabled = (row[0] == "1") if row else False

            self.cursor.execute("SELECT value FROM settings WHERE key = 'steam_mode'")
            row = self.cursor.fetchone()
            self.steam_auto_track_mode = row[0] if row else "prompt"

            self.cursor.execute("SELECT value FROM settings WHERE key = 'steam_auto_stop'")
            row = self.cursor.fetchone()
            self.steam_auto_stop = (row[0] != "0") if row else True
        except Exception:
            pass

    def load_steam_cache(self):
        try:
            self.cursor.execute("SELECT appid, game_name FROM steam_cache")
            for row in self.cursor.fetchall():
                self.steam_name_cache[row[0]] = row[1]
        except Exception:
            pass

    def save_steam_name_to_cache(self, appid, name):
        self.steam_name_cache[appid] = name
        try:
            self.cursor.execute("INSERT OR REPLACE INTO steam_cache (appid, game_name) VALUES (?, ?)", (appid, name))
            self.conn.commit()
        except Exception:
            pass

    def get_running_steam_appid(self):
        if winreg is None:
            return 0
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                appid, _ = winreg.QueryValueEx(key, "RunningAppID")
                return int(appid) if appid else 0
        except (FileNotFoundError, OSError, ValueError):
            return 0

    def get_steam_install_path(self):
        if winreg is not None:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                    val, _ = winreg.QueryValueEx(key, "SteamPath")
                    if val and os.path.exists(val):
                        return val
            except (FileNotFoundError, OSError):
                pass
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam") as key:
                    val, _ = winreg.QueryValueEx(key, "InstallPath")
                    if val and os.path.exists(val):
                        return val
            except (FileNotFoundError, OSError):
                pass
        default_path = r"C:\Program Files (x86)\Steam"
        if os.path.exists(default_path):
            return default_path
        return None

    def get_steam_library_folders(self):
        steam_path = self.get_steam_install_path()
        if not steam_path:
            return []
        folders = [steam_path]
        vdf_path = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
        if os.path.exists(vdf_path):
            try:
                with open(vdf_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                matches = re.findall(r'"path"\s+"([^"]+)"', content)
                for m in matches:
                    clean_path = m.replace(r"\\", os.sep).replace("/", os.sep)
                    if os.path.exists(clean_path) and clean_path not in folders:
                        folders.append(clean_path)
            except Exception:
                pass
        return folders

    def find_local_steam_game_name(self, appid):
        folders = self.get_steam_library_folders()
        for folder in folders:
            acf_path = os.path.join(folder, "steamapps", f"appmanifest_{appid}.acf")
            if os.path.exists(acf_path):
                try:
                    with open(acf_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    m = re.search(r'"name"\s+"([^"]+)"', content)
                    if m:
                        return m.group(1).strip()
                except Exception:
                    pass
        return None

    def fetch_steam_store_name(self, appid):
        url = f"https://store.steampowered.com/api/appdetails?appids={appid}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "GameTimeManager/1.0"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if str(appid) in data and data[str(appid)].get("success"):
                    name = data[str(appid)]["data"].get("name")
                    if name:
                        return name.strip()
        except Exception:
            pass
        return None

    def resolve_steam_game_name(self, appid):
        if appid in self.steam_name_cache:
            return self.steam_name_cache[appid]

        local_name = self.find_local_steam_game_name(appid)
        if local_name:
            self.save_steam_name_to_cache(appid, local_name)
            return local_name

        return None

    def resolve_steam_game_name_async(self, appid):
        def worker():
            name = self.fetch_steam_store_name(appid)
            if not name:
                name = f"Steam Game ({appid})"
            try:
                self.root.after(0, lambda: self._on_steam_name_resolved(appid, name))
            except Exception:
                pass

        t = threading.Thread(target=worker, daemon=True)
        t.start()

    def _on_steam_name_resolved(self, appid, name):
        self.save_steam_name_to_cache(appid, name)
        if self.last_detected_appid == appid:
            self.handle_steam_game_detected(appid, name)

    def handle_steam_game_detected(self, appid, game_name):
        if self.running or self.steam_dialog_active:
            return

        if self.steam_auto_track_mode == "auto":
            self.steam_active_session_appid = appid
            self.start(cli_game_name=game_name)
            self.status_label.configure(text=f"Steam: Auto-started tracking '{game_name}'", text_color=CYAN)
        else:
            self.steam_active_session_appid = appid
            self.open_pre_game_tracker(game_name, steam_appid=appid)

    def check_steam_status(self):
        try:
            if not self.root.winfo_exists():
                return
        except Exception:
            return

        try:
            if not self.steam_detection_enabled:
                return  # the finally block schedules the next check

            current_appid = self.get_running_steam_appid()

            # Game launched or switched
            if current_appid > 0 and current_appid != self.last_detected_appid:
                # If switching from an existing tracked game, auto-save previous if enabled
                if self.last_detected_appid > 0 and self.running and self.steam_auto_stop:
                    if self.steam_active_session_appid == self.last_detected_appid or self.steam_active_session_appid is not None:
                        self.save_to_table()
                        self.status_label.configure(text="Steam: Previous session saved on game switch.", text_color=GREEN)

                self.last_detected_appid = current_appid

                if not self.running and not self.steam_dialog_active:
                    name = self.resolve_steam_game_name(current_appid)
                    if name:
                        self.handle_steam_game_detected(current_appid, name)
                    else:
                        self.resolve_steam_game_name_async(current_appid)

            # Game closed
            elif current_appid == 0 and self.last_detected_appid > 0:
                closed_appid = self.last_detected_appid
                self.last_detected_appid = 0

                # Close pre-game tracker if it was opened for this game and user never answered
                if self.steam_dialog_active:
                    if hasattr(self, 'steam_tracker_dialog') and self.steam_tracker_dialog and self.steam_tracker_dialog.winfo_exists():
                        self.steam_tracker_dialog.destroy()
                    self.steam_dialog_active = False
                    self.steam_active_session_appid = None

                # Auto-stop and save running session
                if self.steam_auto_stop and self.running:
                    if self.steam_active_session_appid == closed_appid or self.steam_active_session_appid is not None:
                        self.save_to_table()
                        self.status_label.configure(text="Steam: Game closed, session saved!", text_color=GREEN)
                        self.steam_active_session_appid = None

        except Exception:
            pass
        finally:
            try:
                if self.root.winfo_exists():
                    self.root.after(2000, self.check_steam_status)
            except Exception:
                pass

    # --- Command Line Server Functions ---
    def setup_server(self):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.server.bind(('localhost', IPC_PORT))
            self.server.listen(1)
            self.server.setblocking(False)
            self.check_server()
        except OSError:
            pass

    def check_server(self):
        try:
            conn, addr = self.server.accept()
            with conn:
                data = conn.recv(1024).decode('utf-8')
                self.process_command(data)
                conn.sendall(b"OK")
        except (BlockingIOError, socket.error):
            pass
        finally:
            self.root.after(200, self.check_server)

    def process_command(self, data):
        try:
            args = json.loads(data)
        except json.JSONDecodeError:
            args = data.strip().split(" ", 1)

        if not args:
            return

        cmd = args[0].lower()
        game_name = args[1] if len(args) > 1 else ""
        tags_input = args[2] if len(args) > 2 else ""

        if cmd == "launch":
            self.open_pre_game_tracker(game_name)

        elif cmd == "start":
            if self.running:
                self.save_to_table()

            self.start(cli_game_name=game_name, cli_tags=tags_input)

        elif cmd == "stop":
            if self.current_start_str != "--/--/---- --:--:--":
                self.save_to_table()
                self.status_label.configure(text="CLI Command: Stopped and Saved!", text_color=CYAN)
            else:
                self.status_label.configure(text="CLI Command: Nothing to save.", text_color=RED)

    # --- Timer Functions ---
    def update_clock(self):
        if self.running:
            current_time = time.time()
            self.elapsed_time = current_time - self.start_time

            mins, secs = divmod(self.elapsed_time, 60)
            hours, mins = divmod(mins, 60)
            hundredths = int((self.elapsed_time % 1) * 100)

            time_str = f"{int(hours):02}:{int(mins):02}:{int(secs):02}.{hundredths:02}"
            self.time_label.configure(text=time_str)

        self.root.after(10, self.update_clock)

    def center_dialog(self, dialog):
        dialog.update_idletasks()
        dialog_width = dialog.winfo_reqwidth()
        dialog_height = dialog.winfo_reqheight()

        main_x = self.root.winfo_x()
        main_y = self.root.winfo_y()
        main_width = self.root.winfo_width()
        main_height = self.root.winfo_height()

        pos_x = int(main_x + (main_width / 2) - (dialog_width / 2))
        pos_y = int(main_y + (main_height / 2) - (dialog_height / 2))

        dialog.geometry(f"+{pos_x}+{pos_y}")

    def ask_game_name(self):
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Start Timer")
        add_header(dialog, "New Session")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="Enter game name (optional):", font=(FONT, 12)).pack(pady=(15, 5))
        entry = ctk.CTkEntry(dialog, width=200)
        entry.pack(padx=20)
        entry.focus_set()

        available_tags = self.get_all_tags()
        tag_vars = {}
        if available_tags:
            ctk.CTkLabel(dialog, text="Select Tags:", font=(FONT, 12)).pack(pady=(15, 5))
            tags_frame = ctk.CTkScrollableFrame(dialog, height=80, width=200)
            tags_frame.pack(padx=20, pady=5)

            for tag in available_tags:
                var = tk.BooleanVar()
                tag_vars[tag] = var
                ctk.CTkCheckBox(tags_frame, text=tag, variable=var).pack(anchor="w", pady=3)

        result = [None, ""]

        def on_ok(event=None):
            selected_tags = [tag for tag, var in tag_vars.items() if var.get()]
            result[0] = entry.get()
            result[1] = ", ".join(selected_tags)
            dialog.destroy()

        def on_cancel(event=None):
            dialog.destroy()

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(pady=20)
        ctk.CTkButton(btn_frame, text="OK", command=on_ok, width=80).pack(side=tk.LEFT, padx=5)
        ctk.CTkButton(btn_frame, text="Cancel", command=on_cancel, width=80, **BTN_GREY).pack(side=tk.LEFT, padx=5)

        dialog.bind("<Return>", on_ok)
        dialog.bind("<Escape>", on_cancel)

        self.center_dialog(dialog)
        self.root.wait_window(dialog)

        return result

    def open_pre_game_tracker(self, game_name, steam_appid=None):
        if self.steam_dialog_active:
            return

        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Pre-Game Tracker")
        add_header(dialog, "Pre-Game Tracker")
        dialog.resizable(False, False)
        dialog.transient(self.root)

        # Attempt to bring to front
        dialog.attributes("-topmost", True)

        if steam_appid is not None:
            self.steam_dialog_active = True
            self.steam_tracker_dialog = dialog

        window_width = 550

        # --- Container Frame ---
        container = ctk.CTkFrame(dialog, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=20, pady=20)

        # --- Build UI Elements ---
        title_label = ctk.CTkLabel(container, text="Do you want to track time?", font=(FONT, 18, "bold"))
        title_label.pack(pady=(10, 15))

        ctk.CTkLabel(container, text="Game Name:", font=(FONT, 12)).pack(pady=(5, 0))

        game_name_display = ctk.CTkLabel(container,
                                         text=game_name if game_name else "Unknown Game",
                                         font=(FONT, 16, "bold"),
                                         text_color=CYAN, wraplength=window_width - 80)
        game_name_display.pack(pady=(5, 15))

        tags_label = ctk.CTkLabel(container, text="Select Tags (Optional):", font=(FONT, 12))
        tags_label.pack(pady=(5, 0))

        tags_frame = ctk.CTkFrame(container, fg_color="transparent")
        tags_frame.pack(pady=5)

        tags = self.get_all_tags()
        tag_vars = {}

        if tags:
            for index, tag in enumerate(tags):
                var = ctk.StringVar(value="off")
                tag_vars[tag] = var
                row_num = index % 5
                col_num = index // 5
                ctk.CTkCheckBox(tags_frame, text=tag, variable=var, onvalue="on", offvalue="off").grid(
                    row=row_num, column=col_num, pady=4, padx=5, sticky="w")
        else:
            ctk.CTkLabel(tags_frame, text="No tags found in DB.", text_color=MUTED).pack(pady=5)

        def start_tracking():
            selected_tags = [tag for tag, var in tag_vars.items() if var.get() == "on"]
            tags_str = ", ".join(selected_tags)

            if self.root.state() == "withdrawn":
                self.root.deiconify()

            if steam_appid is not None:
                self.steam_active_session_appid = steam_appid
                self.steam_dialog_active = False

            self.start(cli_game_name=game_name if game_name else "Unknown Game", cli_tags=tags_str)
            dialog.destroy()

        def cancel_tracking():
            if steam_appid is not None:
                self.steam_active_session_appid = None
                self.steam_dialog_active = False
            if self.root.state() == "withdrawn":
                self.root.destroy()
            else:
                dialog.destroy()

        dialog.protocol("WM_DELETE_WINDOW", cancel_tracking)

        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(20, 10))

        btn_frame.grid_columnconfigure(0, weight=1)
        btn_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(btn_frame, text="Yes, Track", width=120, height=35, font=(FONT, 13, "bold"),
                      command=start_tracking, **BTN_GREEN).grid(row=0, column=0,
                                                                                              padx=(0, 10), sticky="e")

        ctk.CTkButton(btn_frame, text="No", width=120, height=35, font=(FONT, 13, "bold"),
                      command=cancel_tracking, **BTN_RED).grid(row=0, column=1,
                                                                                               padx=(10, 0), sticky="w")

        self.center_dialog(dialog)
        dialog.focus_force()

    def start(self, cli_game_name=None, cli_tags=None):
        if not self.running:
            if self.current_start_str == "--/--/---- --:--:--":

                if cli_game_name is not None:
                    game_input = cli_game_name

                    valid_tags = []
                    if cli_tags:
                        available_tags = self.get_all_tags()
                        available_tags_lower = {t.lower(): t for t in available_tags}

                        for tag in cli_tags.split(","):
                            clean_tag = tag.strip()
                            if clean_tag.lower() in available_tags_lower:
                                valid_tags.append(available_tags_lower[clean_tag.lower()])

                    tags_input = ", ".join(valid_tags)

                    if valid_tags:
                        self.status_label.configure(text=f"CLI: Started '{game_input}' with tags '{tags_input}'",
                                                    text_color=CYAN)
                    else:
                        self.status_label.configure(text=f"CLI: Started '{game_input}' (Invalid tags ignored)",
                                                    text_color=CYAN)

                else:
                    res = self.ask_game_name()
                    if res[0] is None:
                        return
                    game_input = res[0]
                    tags_input = res[1]

                self.game_name_str = game_input
                self.current_tags_str = tags_input

                self.game_name_label.configure(text=self.game_name_str)
                self.tags_label.configure(text=self.current_tags_str)

                self.current_start_str = time.strftime("%d/%m/%Y %H:%M:%S")
                self.start_timestamp_label.configure(text=f"Started: {self.current_start_str}")

            self.current_end_str = "--/--/---- --:--:--"
            self.end_timestamp_label.configure(text="Ended: --/--/---- --:--:--")

            self.start_time = time.time() - self.elapsed_time
            self.running = True
            self.show_running(True)
            self.status_label.configure(text="")

    def stop(self):
        if self.running:
            self.current_end_str = time.strftime("%d/%m/%Y %H:%M:%S")
            self.end_timestamp_label.configure(text=f"Ended: {self.current_end_str}")
            self.running = False
            self.show_running(False)

    def save_to_table(self):
        if self.current_start_str != "--/--/---- --:--:--":
            total_time = self.time_label.cget("text")

            if self.current_end_str == "--/--/---- --:--:--":
                self.stop()

            self.cursor.execute(
                "INSERT INTO history (game_name, tags, start_time, end_time, total_time) VALUES (?, ?, ?, ?, ?)",
                (self.game_name_str, self.current_tags_str, self.current_start_str, self.current_end_str, total_time))
            self.conn.commit()

            self.load_history()

            self.running = False
            self.elapsed_time = 0
            self.current_start_str = "--/--/---- --:--:--"
            self.current_end_str = "--/--/---- --:--:--"
            self.game_name_str = ""
            self.current_tags_str = ""
            self.steam_active_session_appid = None
            self.game_name_label.configure(text="")
            self.tags_label.configure(text="")
            self.time_label.configure(text="00:00:00.00")
            self.start_timestamp_label.configure(text=f"Started: {self.current_start_str}")
            self.end_timestamp_label.configure(text=f"Ended: {self.current_end_str}")

            self.status_label.configure(text="Saved to database and reset!", text_color=GREEN)

    def export_to_txt(self):
        self.cursor.execute("SELECT game_name, tags, start_time, end_time, total_time FROM history ORDER BY id DESC")
        records = self.cursor.fetchall()

        if not records:
            self.status_label.configure(text="Nothing to export.", text_color=RED)
            return

        filename = "Game_Time_Export.txt"

        # --- FIX: Added encoding="utf-8" here so it can handle ALL characters ---
        with open(filename, "w", encoding="utf-8") as file:
            file.write("--- GAME TIME HISTORY LOG ---\n\n")
            for record in records:
                game = record[0] if record[0] else "Unknown Game"
                tags = record[1] if record[1] else "None"
                file.write(
                    f"Game: {game} | Tags: {tags} | Started: {record[2]} | Ended: {record[3]} | Total Time: {record[4]}\n")

        self.status_label.configure(text=f"Successfully exported to {filename}", text_color=GREEN)

    def reset(self):
        self.running = False
        self.show_running(False)
        self.elapsed_time = 0
        self.current_start_str = "--/--/---- --:--:--"
        self.current_end_str = "--/--/---- --:--:--"
        self.game_name_str = ""
        self.current_tags_str = ""
        self.steam_active_session_appid = None
        self.game_name_label.configure(text="")
        self.tags_label.configure(text="")
        self.time_label.configure(text="00:00:00.00")
        self.start_timestamp_label.configure(text=f"Started: {self.current_start_str}")
        self.end_timestamp_label.configure(text=f"Ended: {self.current_end_str}")
        self.status_label.configure(text="Timer reset.", text_color=CYAN)

    def order_pizza(self):
        webbrowser.open("https://www.dominos.nl/menu-pizza/pizza-hawaii-phaw")

    # --- Stats Dialog ---
    def open_stats_dialog(self):
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Statistics Dashboard")
        add_header(dialog, "Statistics Dashboard")
        dialog.geometry("850x780")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        # Filters Frame
        filter_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        filter_frame.pack(pady=15)

        ctk.CTkLabel(filter_frame, text="From (DD/MM/YYYY):").grid(row=0, column=0, padx=5, sticky="e")
        from_entry = ctk.CTkEntry(filter_frame, width=120)
        from_entry.grid(row=0, column=1, padx=5)

        ctk.CTkLabel(filter_frame, text="To (DD/MM/YYYY):").grid(row=0, column=2, padx=5, sticky="e")
        to_entry = ctk.CTkEntry(filter_frame, width=120)
        to_entry.grid(row=0, column=3, padx=5)

        ctk.CTkLabel(filter_frame, text="Game:").grid(row=1, column=0, padx=5, pady=10, sticky="e")
        game_var = tk.StringVar(value="All")
        games = ["All"] + self.get_all_games()
        game_cb = ctk.CTkComboBox(filter_frame, variable=game_var, values=games, state="readonly", width=120)
        game_cb.grid(row=1, column=1, padx=5, pady=10)

        ctk.CTkLabel(filter_frame, text="Tag:").grid(row=1, column=2, padx=5, pady=10, sticky="e")
        tag_var = tk.StringVar(value="All")
        tags = ["All"] + self.get_all_tags()
        tag_cb = ctk.CTkComboBox(filter_frame, variable=tag_var, values=tags, state="readonly", width=120)
        tag_cb.grid(row=1, column=3, padx=5, pady=10)

        # Dynamic Total Time Label
        total_time_label = ctk.CTkLabel(dialog, text="Total Time: 00:00:00.00", font=(FONT, 16, "bold"),
                                        text_color=CYAN)
        total_time_label.pack(pady=5)

        # Charts Area
        charts_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        charts_frame.pack(fill=tk.X, padx=20, pady=5)

        canvas_bg = pick(PANEL)

        # Game Pie Chart Container
        game_chart_frame = ctk.CTkFrame(charts_frame)
        game_chart_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        ctk.CTkLabel(game_chart_frame, text="Time Spent per Game", font=(FONT, 12, "bold")).pack(pady=(5, 0))
        game_canvas = tk.Canvas(game_chart_frame, width=250, height=250, bg=canvas_bg, highlightthickness=0)
        game_canvas.pack(pady=5)
        game_legend = ctk.CTkFrame(game_chart_frame, fg_color="transparent")
        game_legend.pack(pady=5)

        # Tag Pie Chart Container
        tag_chart_frame = ctk.CTkFrame(charts_frame)
        tag_chart_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5)
        ctk.CTkLabel(tag_chart_frame, text="Time Spent per Tag", font=(FONT, 12, "bold")).pack(pady=(5, 0))
        tag_canvas = tk.Canvas(tag_chart_frame, width=250, height=250, bg=canvas_bg, highlightthickness=0)
        tag_canvas.pack(pady=5)
        tag_legend = ctk.CTkFrame(tag_chart_frame, fg_color="transparent")
        tag_legend.pack(pady=5)

        # Table Area (Below Pie Charts)
        table_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        table_frame.pack(fill=tk.BOTH, expand=True, padx=25, pady=10)

        ctk.CTkLabel(table_frame, text="Filtered Entries (Recent 20 max)", font=(FONT, 12, "bold")).pack(
            anchor="w")

        columns = ("game", "tags", "start", "total")
        stats_tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=8)

        stats_tree.heading("game", text="Game Name", anchor="w")
        stats_tree.heading("tags", text="Tags", anchor="w")
        stats_tree.heading("start", text="Start Time", anchor="w")
        stats_tree.heading("total", text="Total Time", anchor="w")

        stats_tree.column("game", width=180)
        stats_tree.column("tags", width=180)
        stats_tree.column("start", width=160)
        stats_tree.column("total", width=120)

        stats_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Chart Colors
        chart_colors = ["#00c8e0", "#ff2e97", "#8b5cff", "#1fd977", "#ffb020", "#3d8bff", "#ff6a3d", "#d14bff",
                        "#b6d912", "#ff4d5e"]

        def time_to_seconds(t_str):
            try:
                parts = t_str.split(':')
                return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
            except:
                return 0

        def update_stats():
            from_date = from_entry.get().strip()
            to_date = to_entry.get().strip()
            selected_game = game_var.get()
            selected_tag = tag_var.get()

            dt_from = None
            dt_to = None

            try:
                if from_date:
                    dt_from = datetime.strptime(from_date, "%d/%m/%Y")
                if to_date:
                    dt_to = datetime.strptime(to_date, "%d/%m/%Y")
                    dt_to = dt_to.replace(hour=23, minute=59, second=59)
            except ValueError:
                messagebox.showerror("Error", "Invalid date format. Use DD/MM/YYYY", parent=dialog)
                return

            self.cursor.execute("SELECT game_name, tags, start_time, total_time FROM history")
            records = self.cursor.fetchall()

            filtered_records = []
            for rec in records:
                rec_game = rec[0] if rec[0] else "Unknown"
                rec_tags = rec[1] if rec[1] else "None"
                rec_start = rec[2]
                rec_total = rec[3]

                try:
                    rec_dt = datetime.strptime(rec_start, "%d/%m/%Y %H:%M:%S")
                except ValueError:
                    continue

                if dt_from and rec_dt < dt_from: continue
                if dt_to and rec_dt > dt_to: continue

                if selected_game != "All" and rec_game != selected_game:
                    continue

                if selected_tag != "All":
                    tag_list = [t.strip() for t in rec_tags.split(",")]
                    if selected_tag not in tag_list:
                        continue

                filtered_records.append((rec_game, rec_tags, rec_start, rec_total))

            for row in stats_tree.get_children():
                stats_tree.delete(row)

            recent_20 = list(reversed(filtered_records))[:20]
            for r in recent_20:
                stats_tree.insert("", tk.END, values=(r[0], r[1], r[2], r[3]))

            total_seconds = sum(time_to_seconds(r[3]) for r in filtered_records)
            hours, remainder = divmod(total_seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            total_time_label.configure(text=f"Total Time: {int(hours):02}:{int(minutes):02}:{seconds:05.2f}")

            game_totals = {}
            tag_totals = {}
            for r in filtered_records:
                g = r[0]
                sec = time_to_seconds(r[3])

                if sec <= 0:
                    continue

                game_totals[g] = game_totals.get(g, 0) + sec

                t_str = r[1]
                if t_str and t_str != "None":
                    t_list = [t.strip() for t in t_str.split(",") if t.strip()]
                    for t in t_list:
                        if selected_tag != "All" and t != selected_tag:
                            continue
                        tag_totals[t] = tag_totals.get(t, 0) + sec
                else:
                    if selected_tag == "All":
                        tag_totals["None"] = tag_totals.get("None", 0) + sec

            draw_pie(game_canvas, game_legend, game_totals)
            draw_pie(tag_canvas, tag_legend, tag_totals)

        def draw_pie(canvas, legend_frame, data_dict):
            canvas.delete("all")
            for widget in legend_frame.winfo_children():
                widget.destroy()

            valid_items = {k: v for k, v in data_dict.items() if v > 0}
            total = sum(valid_items.values())

            if total <= 0:
                canvas.create_text(125, 125, text="No Data Available", fill=pick(MUTED), font=(FONT, 12))
                return

            start_angle = 0
            items = list(valid_items.items())
            items.sort(key=lambda x: x[1], reverse=True)

            for i, (key, val) in enumerate(items):
                extent = (val / total) * 360
                color = chart_colors[i % len(chart_colors)]

                if extent >= 359.9:
                    canvas.create_oval(25, 25, 225, 225, fill=color, outline=canvas_bg)
                else:
                    draw_extent = max(1.0, extent)
                    canvas.create_arc(25, 25, 225, 225, start=start_angle, extent=draw_extent, fill=color,
                                      outline=canvas_bg, style=tk.PIESLICE)

                start_angle += extent

                if i < 7:
                    row = ctk.CTkFrame(legend_frame, fg_color="transparent")
                    row.pack(anchor="w", pady=1)

                    color_box = ctk.CTkLabel(row, text="", fg_color=color, width=15, height=15, corner_radius=2)
                    color_box.pack(side=tk.LEFT, padx=(0, 5))

                    h, m = divmod(int(val), 3600)
                    m, s = divmod(m, 60)
                    time_str = f"{h}h {m}m {s}s"
                    ctk.CTkLabel(row, text=f"{key} ({time_str})", font=(FONT, 11)).pack(side=tk.LEFT)
                elif i == 7:
                    ctk.CTkLabel(legend_frame, text="...and more", font=(FONT, 10, "italic"),
                                 text_color=MUTED).pack(anchor="w")

            canvas.create_oval(75, 75, 175, 175, fill=canvas_bg, outline=canvas_bg)  # hole of the ring

        apply_btn = ctk.CTkButton(filter_frame, text="Apply Filters", command=update_stats, width=100,
                                  **BTN_GREEN)
        apply_btn.grid(row=1, column=4, padx=15, pady=10)

        self.center_dialog(dialog)
        update_stats()

    def get_dlcs_for_game(self, game_name):
        self.cursor.execute("SELECT dlc_name FROM dlcs WHERE game_name = ? ORDER BY id", (game_name,))
        return [row[0] for row in self.cursor.fetchall()]

    def open_games_dialog(self):
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Games & DLC Management")
        add_header(dialog, "Games & DLC")
        dialog.geometry("500x500")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_dialog(dialog)

        # Game Selection
        select_label = ctk.CTkLabel(dialog, text="Select Game:", font=(FONT, 14, "bold"))
        select_label.pack(pady=(20, 5))
        
        games = self.get_all_games()
        if not games:
            ctk.CTkLabel(dialog, text="No games found in history.", text_color=MUTED).pack(pady=10)
            ctk.CTkButton(dialog, text="Close", command=dialog.destroy).pack(pady=20)
            return

        # DLC Listbox and Frame
        ctk.CTkLabel(dialog, text="DLCs for selected game:", font=(FONT, 12)).pack(pady=(20, 5))
        
        listbox_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        listbox_frame.pack(fill=tk.BOTH, expand=True, padx=20)

        dlc_listbox = tk.Listbox(listbox_frame, bg=pick(FIELD), fg=pick(TEXT), selectbackground=pick(SELECT),
                                 selectforeground=pick(TEXT), font=(FONT, 12), highlightthickness=0, borderwidth=0)
        dlc_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        def refresh_dlc_list(selected_game):
            dlc_listbox.delete(0, tk.END)
            for dlc in self.get_dlcs_for_game(selected_game):
                if dlc:
                    dlc_listbox.insert(tk.END, dlc)

        def move_up():
            selected = dlc_listbox.curselection()
            if not selected or selected[0] == 0:
                return
            
            idx = selected[0]
            current_game = game_cb.get()
            dlcs = self.get_dlcs_for_game(current_game)
            
            name_to_move = dlcs[idx]
            name_above = dlcs[idx-1]
            
            temp_name = f"TEMP_SWAP_{time.time()}"
            self.cursor.execute("UPDATE dlcs SET dlc_name = ? WHERE game_name = ? AND dlc_name = ?", (temp_name, current_game, name_to_move))
            self.cursor.execute("UPDATE dlcs SET dlc_name = ? WHERE game_name = ? AND dlc_name = ?", (name_to_move, current_game, name_above))
            self.cursor.execute("UPDATE dlcs SET dlc_name = ? WHERE game_name = ? AND dlc_name = ?", (name_above, current_game, temp_name))
            self.conn.commit()
            
            refresh_dlc_list(current_game)
            dlc_listbox.select_set(idx - 1)

        def move_down():
            selected = dlc_listbox.curselection()
            current_game = game_cb.get()
            dlcs = self.get_dlcs_for_game(current_game)
            if not selected or selected[0] >= len(dlcs) - 1:
                return
            
            idx = selected[0]
            name_to_move = dlcs[idx]
            name_below = dlcs[idx+1]
            
            temp_name = f"TEMP_SWAP_{time.time()}"
            self.cursor.execute("UPDATE dlcs SET dlc_name = ? WHERE game_name = ? AND dlc_name = ?", (temp_name, current_game, name_to_move))
            self.cursor.execute("UPDATE dlcs SET dlc_name = ? WHERE game_name = ? AND dlc_name = ?", (name_to_move, current_game, name_below))
            self.cursor.execute("UPDATE dlcs SET dlc_name = ? WHERE game_name = ? AND dlc_name = ?", (name_below, current_game, temp_name))
            self.conn.commit()
            
            refresh_dlc_list(current_game)
            dlc_listbox.select_set(idx + 1)

        move_btn_frame = ctk.CTkFrame(listbox_frame, fg_color="transparent")
        move_btn_frame.pack(side=tk.LEFT, padx=(5, 0))
        
        ctk.CTkButton(move_btn_frame, text="▲", width=30, command=move_up).pack(pady=2)
        ctk.CTkButton(move_btn_frame, text="▼", width=30, command=move_down).pack(pady=2)

        game_cb = ctk.CTkComboBox(dialog, values=games, command=refresh_dlc_list)
        game_cb.pack(pady=5, after=select_label)
        game_cb.set(games[0])
        refresh_dlc_list(games[0])

        def on_game_type(event):
            typed = game_cb.get()
            if typed == "":
                game_cb.configure(values=games)
            else:
                filtered = [g for g in games if typed.lower() in g.lower()]
                game_cb.configure(values=filtered)
            
            # If the typed value matches exactly, refresh the list
            if typed in games:
                refresh_dlc_list(typed)

        game_cb.bind("<KeyRelease>", on_game_type)

        def add_dlc():
            current_game = game_cb.get()
            if current_game not in games:
                messagebox.showwarning("Warning", f"The game '{current_game}' does not exist in history.", parent=dialog)
                return
            dlc_dialog = ctk.CTkInputDialog(text=f"Enter DLC name for '{current_game}':", title="Add DLC")
            new_dlc = dlc_dialog.get_input()
            if new_dlc and new_dlc.strip():
                try:
                    self.cursor.execute("INSERT INTO dlcs (game_name, dlc_name) VALUES (?, ?)", 
                                        (current_game, new_dlc.strip()))
                    self.conn.commit()
                    refresh_dlc_list(current_game)
                except sqlite3.IntegrityError:
                    messagebox.showerror("Error", "This DLC already exists for this game!", parent=dialog)
            elif new_dlc is not None:
                messagebox.showwarning("Warning", "DLC name cannot be empty.", parent=dialog)

        def edit_dlc():
            current_game = game_cb.get()
            if current_game not in games:
                messagebox.showwarning("Warning", f"The game '{current_game}' does not exist in history.", parent=dialog)
                return
            selected = dlc_listbox.curselection()
            if not selected:
                messagebox.showwarning("Warning", "Select a DLC to edit.", parent=dialog)
                return
            
            old_dlc = dlc_listbox.get(selected[0])

            dlc_dialog = ctk.CTkInputDialog(text=f"Enter new name for DLC (currently '{old_dlc}'):", title="Edit DLC")
            new_dlc = dlc_dialog.get_input()

            if new_dlc and new_dlc.strip():
                try:
                    self.cursor.execute("UPDATE dlcs SET dlc_name = ? WHERE game_name = ? AND dlc_name = ?",
                                        (new_dlc.strip(), current_game, old_dlc))
                    self.conn.commit()
                    refresh_dlc_list(current_game)
                except sqlite3.IntegrityError:
                    messagebox.showerror("Error", "This DLC name already exists for this game!", parent=dialog)
            elif new_dlc is not None:
                messagebox.showwarning("Warning", "DLC name cannot be empty.", parent=dialog)

        def delete_dlc():
            current_game = game_cb.get()
            if current_game not in games:
                messagebox.showwarning("Warning", f"The game '{current_game}' does not exist in history.", parent=dialog)
                return
            selected = dlc_listbox.curselection()
            if not selected:
                messagebox.showwarning("Warning", "Select a DLC to delete.", parent=dialog)
                return
            
            dlc_to_delete = dlc_listbox.get(selected[0])
            
            confirm = messagebox.askyesno("Confirm", f"Delete DLC '{dlc_to_delete}' from '{current_game}'?", parent=dialog)
            if confirm:
                self.cursor.execute("DELETE FROM dlcs WHERE game_name = ? AND dlc_name = ?", (current_game, dlc_to_delete))
                self.conn.commit()
                refresh_dlc_list(current_game)

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(pady=20)
        ctk.CTkButton(btn_frame, text="Add", command=add_dlc, width=80).pack(side=tk.LEFT, padx=5)
        ctk.CTkButton(btn_frame, text="Edit", command=edit_dlc, width=80).pack(side=tk.LEFT, padx=5)
        ctk.CTkButton(btn_frame, text="Delete", command=delete_dlc, width=80, **BTN_RED).pack(side=tk.LEFT, padx=5)

    def open_report_dialog(self):
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Game Timeline Report")
        add_header(dialog, "Timeline Report")
        dialog.geometry("600x700")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_dialog(dialog)

        # Game Selection
        select_label = ctk.CTkLabel(dialog, text="Select Game:", font=(FONT, 14, "bold"))
        select_label.pack(pady=(20, 5))
        
        games = self.get_all_games()
        if not games:
            ctk.CTkLabel(dialog, text="No games found in history.", text_color=MUTED).pack(pady=10)
            ctk.CTkButton(dialog, text="Close", command=dialog.destroy).pack(pady=20)
            return

        report_text = ctk.CTkTextbox(dialog, width=550, height=430, font=(MONO, 12))
        report_text.pack(pady=10, padx=20)

        def generate_report(selected_game):
            import re
            report_text.configure(state="normal")
            report_text.delete("1.0", tk.END)
            
            # Fetch all history for this game
            self.cursor.execute("SELECT tags, start_time, total_time FROM history WHERE game_name = ?", (selected_game,))
            history = self.cursor.fetchall()
            
            # Fetch all named DLCs for this game from db
            dlcs = self.get_dlcs_for_game(selected_game)
            # Filter out any lingering null/empty strings
            dlcs = [d for d in dlcs if d and d.strip()]
            
            def time_to_seconds(t_str):
                try:
                    parts = t_str.split(':')
                    return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
                except:
                    return 0

            def seconds_to_hms(total_seconds):
                hours, remainder = divmod(int(total_seconds), 3600)
                minutes, seconds = divmod(remainder, 60)
                return f"{hours:02}:{minutes:02}:{seconds:02}.00"

            def get_timeline_and_stats(section_name, is_base_game, start_tag_any, start_tag_100, hundred_tag):
                relevant_starts = []
                hundred_starts = []
                any_sec = 0
                hundred_sec = 0
                
                for tags_str, start_time_str, total_time_str in history:
                    tags = [t.strip() for t in tags_str.split(",")]
                    try:
                        dt = datetime.strptime(start_time_str, "%d/%m/%Y %H:%M:%S")
                        sec = time_to_seconds(total_time_str)
                        
                        if start_tag_any in tags or start_tag_100 in tags:
                            relevant_starts.append((dt, start_time_str))
                        if hundred_tag in tags:
                            hundred_starts.append((dt, start_time_str))
                            
                        if start_tag_any in tags:
                            any_sec += sec
                        if hundred_tag in tags:
                            hundred_sec += sec
                            
                    except ValueError:
                        continue
                
                relevant_starts.sort()
                hundred_starts.sort()
                
                def format_date(dt_str):
                    if dt_str == "empty": return "empty"
                    return dt_str.split(" ")[0]

                started = format_date(relevant_starts[0][1]) if relevant_starts else "empty"
                finished = format_date(relevant_starts[-1][1]) if relevant_starts else "empty"
                hundred_p = format_date(hundred_starts[-1][1]) if hundred_starts else "empty"
                
                # Logic for finish time: 
                # Base Game: any% total, fallback to 100% total
                # DLC: any% total
                if is_base_game:
                    finish_time = any_sec if any_sec > 0 else hundred_sec
                else:
                    finish_time = any_sec

                section_report = f"{section_name}:\n"
                section_report += f"Started: {started}\n"
                section_report += f"Finished: {finished} - time: {seconds_to_hms(finish_time)}\n"
                section_report += f"100%'d: {hundred_p} - time: {seconds_to_hms(hundred_sec)}\n"
                
                return section_report, any_sec, hundred_sec

            report = f"Timeline ({selected_game}):\n\n"
            total_any = 0
            total_hundred = 0
            
            # Base Game Section
            bg_report, bg_any, bg_100 = get_timeline_and_stats("Base game", True, "Base game - any%", "Base game - 100%", "Base game - 100%")
            report += bg_report + "\n---\n\n"
            total_any += bg_any
            total_hundred += bg_100
            
            # Dynamically determine the maximum DLC number from history tags
            max_dlc_num = 0
            for tags_str, _, _ in history:
                tags = [t.strip() for t in tags_str.split(",")]
                for tag in tags:
                    match = re.search(r'DLC (\d+) -', tag, re.IGNORECASE)
                    if match:
                        max_dlc_num = max(max_dlc_num, int(match.group(1)))

            # Number of DLC sections is max of registered DLCs or those found in history
            total_dlcs_to_show = max(len(dlcs), max_dlc_num)

            # DLC Sections
            for i in range(1, total_dlcs_to_show + 1):
                if i <= len(dlcs) and dlcs[i-1]:
                    dlc_display_name = dlcs[i-1]
                else:
                    dlc_display_name = f"DLC {i} - name missing"
                
                dlc_report, dlc_any, dlc_100 = get_timeline_and_stats(f"DLC {i} ({dlc_display_name})", False, f"DLC {i} - any%", f"DLC {i} - 100%", f"DLC {i} - 100%")
                report += dlc_report + "\n---\n\n"
                total_any += dlc_any
                total_hundred += dlc_100
            
            report += "Total time:\n"
            report += f"any%: {seconds_to_hms(total_any)}\n"
            report += f"100%: {seconds_to_hms(total_hundred)}\n"
            
            report_text.insert(tk.END, report)
            report_text.configure(state="disabled")
            
            report_text.insert(tk.END, report)
            report_text.configure(state="disabled")

        game_cb = ctk.CTkComboBox(dialog, values=games, command=generate_report, width=300)
        game_cb.pack(pady=5, after=select_label)
        game_cb.set(games[0])
        generate_report(games[0])

        def on_game_type(event):
            typed = game_cb.get()
            if typed == "":
                game_cb.configure(values=games)
            else:
                filtered = [g for g in games if typed.lower() in g.lower()]
                game_cb.configure(values=filtered)
            
            if typed in games:
                generate_report(typed)

        game_cb.bind("<KeyRelease>", on_game_type)

        ctk.CTkButton(dialog, text="Close", command=dialog.destroy).pack(pady=20)

    # --- Tags Settings Dialog ---

    def open_settings_dialog(self, target_tab=None):
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Settings")
        add_header(dialog, "Settings")
        dialog.geometry("480x600")
        dialog.resizable(False, False)
        dialog.transient(self.root)

        # Grab set initially
        dialog.grab_set()

        self.center_dialog(dialog)

        tabview = ctk.CTkTabview(dialog)
        tabview.pack(fill=tk.BOTH, expand=True, padx=15, pady=(5, 15))

        tab_tags = tabview.add("Tags")
        tab_backup = tabview.add("Backup")
        tab_steam = tabview.add("Steam")
        tab_appearance = tabview.add("Appearance")

        if target_tab:
            tabview.set(target_tab)

        # --- TAGS TAB ---
        ctk.CTkLabel(tab_tags, text="Available Tags:", font=(FONT, 14, "bold")).pack(pady=(10, 5))

        listbox_frame = ctk.CTkFrame(tab_tags, fg_color="transparent")
        listbox_frame.pack(fill=tk.BOTH, expand=True, padx=10)

        tag_listbox = tk.Listbox(listbox_frame, bg=pick(FIELD), fg=pick(TEXT), selectbackground=pick(SELECT),
                                 selectforeground=pick(TEXT), font=(FONT, 12), highlightthickness=0, borderwidth=0)
        tag_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        def refresh_listbox():
            tag_listbox.delete(0, tk.END)
            for tag in self.get_all_tags():
                tag_listbox.insert(tk.END, tag)

        refresh_listbox()

        def add_tag():
            tag_dialog = ctk.CTkInputDialog(text="Enter new tag name:", title="Add Tag")
            new_tag = tag_dialog.get_input()
            if new_tag and new_tag.strip():
                try:
                    self.cursor.execute("INSERT INTO tags (tag_name) VALUES (?)", (new_tag.strip(),))
                    self.conn.commit()
                    refresh_listbox()
                except sqlite3.IntegrityError:
                    messagebox.showerror("Error", "Tag already exists!", parent=dialog)

        def edit_tag():
            selected = tag_listbox.curselection()
            if not selected:
                messagebox.showwarning("Warning", "Select a tag to edit.", parent=dialog)
                return
            old_tag = tag_listbox.get(selected[0])

            tag_dialog = ctk.CTkInputDialog(text=f"Enter new tag name for '{old_tag}':", title="Edit Tag")
            new_tag = tag_dialog.get_input()

            if new_tag and new_tag.strip():
                try:
                    self.cursor.execute("UPDATE tags SET tag_name = ? WHERE tag_name = ?", (new_tag.strip(), old_tag))
                    self.conn.commit()
                    refresh_listbox()
                except sqlite3.IntegrityError:
                    messagebox.showerror("Error", "Tag already exists!", parent=dialog)

        def delete_tag():
            selected = tag_listbox.curselection()
            if not selected:
                messagebox.showwarning("Warning", "Select a tag to delete.", parent=dialog)
                return
            tag_to_delete = tag_listbox.get(selected[0])
            confirm = messagebox.askyesno("Confirm", f"Delete tag '{tag_to_delete}'?", parent=dialog)
            if confirm:
                self.cursor.execute("DELETE FROM tags WHERE tag_name = ?", (tag_to_delete,))
                self.conn.commit()
                refresh_listbox()

        tag_btn_frame = ctk.CTkFrame(tab_tags, fg_color="transparent")
        tag_btn_frame.pack(pady=15)
        ctk.CTkButton(tag_btn_frame, text="Add", command=add_tag, width=70).pack(side=tk.LEFT, padx=5)
        ctk.CTkButton(tag_btn_frame, text="Edit", command=edit_tag, width=70).pack(side=tk.LEFT, padx=5)
        ctk.CTkButton(tag_btn_frame, text="Delete", command=delete_tag, width=70, **BTN_RED).pack(side=tk.LEFT, padx=5)

        # --- BACKUP TAB ---
        ctk.CTkLabel(tab_backup, text="Backup Configuration", font=(FONT, 14, "bold")).pack(pady=(10, 15))

        # Interval
        self.cursor.execute("SELECT value FROM settings WHERE key = 'backup_interval'")
        row = self.cursor.fetchone()
        current_interval = row[0] if row else "none"

        ctk.CTkLabel(tab_backup, text="Backup Interval:").pack(anchor="w", padx=20)
        interval_var = ctk.StringVar(value=current_interval)
        interval_menu = ctk.CTkOptionMenu(tab_backup, values=["none", "daily", "weekly", "monthly"],
                                          variable=interval_var)
        interval_menu.pack(fill="x", padx=20, pady=(5, 10))

        # Max Backups
        self.cursor.execute("SELECT value FROM settings WHERE key = 'max_backups'")
        row = self.cursor.fetchone()
        current_max = row[0] if row else "5"

        ctk.CTkLabel(tab_backup, text="Max Backups to Keep:").pack(anchor="w", padx=20)
        max_backups_entry = ctk.CTkEntry(tab_backup)
        max_backups_entry.pack(fill="x", padx=20, pady=(5, 10))
        max_backups_entry.insert(0, current_max)

        # Path
        self.cursor.execute("SELECT value FROM settings WHERE key = 'backup_path'")
        row = self.cursor.fetchone()
        current_path = row[0] if row else ""

        ctk.CTkLabel(tab_backup, text="Backup Location:").pack(anchor="w", padx=20)
        path_frame = ctk.CTkFrame(tab_backup, fg_color="transparent")
        path_frame.pack(fill="x", padx=20, pady=5)

        path_entry = ctk.CTkEntry(path_frame, placeholder_text="No location set")
        path_entry.pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
        path_entry.insert(0, current_path)

        def browse_path():
            folder = filedialog.askdirectory(parent=dialog)
            if folder:
                path_entry.delete(0, tk.END)
                path_entry.insert(0, folder)

        ctk.CTkButton(path_frame, text="Browse", width=70, command=browse_path).pack(side=tk.RIGHT)

        def save_backup_settings():
            new_interval = interval_var.get()
            new_path = path_entry.get().strip()
            new_max = max_backups_entry.get().strip()

            if not new_max.isdigit():
                messagebox.showerror("Error", "Max backups must be a number.", parent=dialog)
                return

            if new_interval != "none" and not new_path:
                messagebox.showerror("Error", "Please select a backup location or set interval to 'none'.",
                                     parent=dialog)
                return

            self.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('backup_interval', ?)",
                                (new_interval,))
            self.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('backup_path', ?)",
                                (new_path,))
            self.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('max_backups', ?)",
                                (new_max,))
            self.conn.commit()
            messagebox.showinfo("Success", "Backup settings saved!", parent=dialog)

        ctk.CTkButton(tab_backup, text="Save Backup Settings", width=190, command=save_backup_settings,
                      **BTN_GREEN).pack(pady=10)

        # Last Backup Info
        self.cursor.execute("SELECT value FROM settings WHERE key = 'last_backup'")
        row = self.cursor.fetchone()
        last_backup_time = row[0] if row else "Never"

        self.last_backup_label = ctk.CTkLabel(tab_backup, text=f"Last successful backup: {last_backup_time}",
                                              font=(FONT, 11, "italic"), text_color=MUTED)
        self.last_backup_label.pack(pady=(5, 10))

        ctk.CTkButton(tab_backup, text="Perform Manual Backup", width=190, command=self.perform_backup,
                      **BTN_GREEN).pack(pady=5)

        ctk.CTkLabel(tab_backup, text="Manual Restore", font=(FONT, 12, "bold")).pack(pady=(10, 5))
        ctk.CTkButton(tab_backup, text="Import Backup", width=190, command=self.import_backup).pack(pady=5)

        # --- STEAM TAB ---
        ctk.CTkLabel(tab_steam, text="Steam Integration", font=(FONT, 14, "bold")).pack(pady=(10, 5))
        ctk.CTkLabel(tab_steam, text="Automatically detect when you launch a game on Steam\nand fetch the game name without CMD/PowerShell.",
                     font=(FONT, 11, "italic"), text_color=MUTED, justify="center").pack(pady=(0, 15))

        # Main Switch
        steam_toggle_var = ctk.StringVar(value="on" if self.steam_detection_enabled else "off")

        def on_toggle_switch():
            is_enabled = (steam_toggle_var.get() == "on")
            self.steam_detection_enabled = is_enabled
            self.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('steam_detection', ?)",
                                ("1" if is_enabled else "0",))
            self.conn.commit()

        steam_switch = ctk.CTkSwitch(tab_steam, text="Enable Steam Auto-Detection",
                                     variable=steam_toggle_var, onvalue="on", offvalue="off",
                                     command=on_toggle_switch, font=(FONT, 12, "bold"))
        steam_switch.pack(pady=10, padx=20, anchor="w")

        # Options Container Frame
        steam_options_frame = ctk.CTkFrame(tab_steam, fg_color="transparent")
        steam_options_frame.pack(fill="x", padx=20, pady=5)

        ctk.CTkLabel(steam_options_frame, text="When a Steam game starts:", font=(FONT, 12, "bold")).pack(anchor="w", pady=(5, 2))

        launch_mode_var = ctk.StringVar(value="Prompt with Pre-Game Tracker" if self.steam_auto_track_mode == "prompt" else "Start timer automatically")
        launch_menu = ctk.CTkOptionMenu(steam_options_frame,
                                        values=["Prompt with Pre-Game Tracker", "Start timer automatically"],
                                        variable=launch_mode_var)
        launch_menu.pack(fill="x", pady=(2, 10))

        auto_stop_var = ctk.StringVar(value="on" if self.steam_auto_stop else "off")
        auto_stop_check = ctk.CTkCheckBox(steam_options_frame, text="Auto-stop and save timer when game exits",
                                          variable=auto_stop_var, onvalue="on", offvalue="off")
        auto_stop_check.pack(anchor="w", pady=5)

        def save_steam_settings():
            mode_val = "prompt" if "Prompt" in launch_mode_var.get() else "auto"
            stop_val = "1" if auto_stop_var.get() == "on" else "0"

            self.steam_auto_track_mode = mode_val
            self.steam_auto_stop = (stop_val == "1")

            self.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('steam_mode', ?)", (mode_val,))
            self.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('steam_auto_stop', ?)", (stop_val,))
            self.conn.commit()

            messagebox.showinfo("Success", "Steam settings saved!", parent=dialog)

        ctk.CTkButton(steam_options_frame, text="Save Steam Settings", width=190, command=save_steam_settings,
                      **BTN_GREEN).pack(pady=(12, 10))

        # Status & Diagnostic Box
        diag_frame = ctk.CTkFrame(tab_steam, corner_radius=10)
        diag_frame.pack(fill="x", padx=20, pady=(10, 5))

        ctk.CTkLabel(diag_frame, text="Live Steam Status", font=(FONT, 12, "bold")).pack(pady=(8, 2))

        status_text_var = tk.StringVar(value="Checking Steam status...")
        status_display = ctk.CTkLabel(diag_frame, textvariable=status_text_var, font=(FONT, 11), text_color=CYAN, wraplength=380)
        status_display.pack(pady=2, padx=10)

        def check_current_status():
            appid = self.get_running_steam_appid()
            if appid == 0:
                steam_path = self.get_steam_install_path()
                if steam_path:
                    status_text_var.set("Steam client found. No game is currently running.")
                else:
                    status_text_var.set("Steam client not detected on this machine.")
            else:
                cached_name = self.steam_name_cache.get(appid)
                if cached_name:
                    status_text_var.set(f"Detected running game: {cached_name} (AppID: {appid})")
                else:
                    local_name = self.find_local_steam_game_name(appid)
                    if local_name:
                        self.save_steam_name_to_cache(appid, local_name)
                        status_text_var.set(f"Detected running game: {local_name} (AppID: {appid})")
                    else:
                        status_text_var.set(f"Detected running AppID: {appid} (querying Steam...)")
                        def async_lookup():
                            name = self.fetch_steam_store_name(appid) or f"Steam Game ({appid})"
                            def update_ui():
                                self.save_steam_name_to_cache(appid, name)
                                status_text_var.set(f"Detected running game: {name} (AppID: {appid})")
                            try:
                                self.root.after(0, update_ui)
                            except Exception:
                                pass
                        threading.Thread(target=async_lookup, daemon=True).start()

        ctk.CTkButton(diag_frame, text="Check Now", width=90, height=26, command=check_current_status).pack(pady=(4, 8))
        check_current_status()

        # --- APPEARANCE TAB ---
        ctk.CTkLabel(tab_appearance, text="UI Theme:", font=(FONT, 14, "bold")).pack(pady=(30, 10))

        def change_theme_event(new_mode):
            # 1. Release the grab lock temporarily so the app doesn't freeze during the heavy redraw
            dialog.grab_release()

            def apply_theme():
                # 2. Change the global theme
                ctk.set_appearance_mode(new_mode)
                self.apply_theme_to_legacy_widgets()

                tag_listbox.configure(bg=pick(FIELD), fg=pick(TEXT), selectbackground=pick(SELECT),
                                      selectforeground=pick(TEXT))

                def restore_focus_and_lock():
                    # 3. Force the window back to the front and re-apply the grab lock
                    dialog.deiconify()
                    dialog.lift()
                    dialog.attributes("-topmost", True)
                    dialog.attributes("-topmost", False)
                    dialog.focus_force()
                    dialog.grab_set()

                    # Wait 250ms for CustomTkinter to fully finish drawing the new theme

                dialog.after(250, restore_focus_and_lock)

            # Wait 100ms so the OptionMenu dropdown has time to visually close first
            dialog.after(100, apply_theme)

        appearance_menu = ctk.CTkOptionMenu(tab_appearance, values=["System", "Dark", "Light"],
                                            command=change_theme_event)
        appearance_menu.pack(pady=10)
        appearance_menu.set(ctk.get_appearance_mode())

    # --- Combined Add/Edit Entry Function ---
    def open_entry_dialog(self, is_edit=False):
        selected_item = None

        if is_edit:
            selected_items = self.tree.selection()
            if not selected_items:
                self.status_label.configure(text="Select an entry to edit first.", text_color=RED)
                return
            selected_item = selected_items[0]

        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Edit Entry" if is_edit else "Add Manual Entry")
        add_header(dialog, "Edit Entry" if is_edit else "Add Entry")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="Game Name (Optional)", font=(FONT, 12)).pack(pady=(15, 2))
        game_entry = ctk.CTkEntry(dialog, width=200)
        game_entry.pack()

        # Tags Input
        available_tags = self.get_all_tags()
        tag_vars = {}
        current_tags_list = []

        if is_edit:
            vals = self.tree.item(selected_item, "values")
            if vals[1]:
                current_tags_list = [t.strip() for t in vals[1].split(",")]

        if available_tags:
            ctk.CTkLabel(dialog, text="Select Tags:", font=(FONT, 12)).pack(pady=(10, 0))
            tags_frame = ctk.CTkScrollableFrame(dialog, height=80, width=200)
            tags_frame.pack(padx=20, pady=5)

            for tag in available_tags:
                var = tk.BooleanVar()
                if is_edit and tag in current_tags_list:
                    var.set(True)

                tag_vars[tag] = var
                ctk.CTkCheckBox(tags_frame, text=tag, variable=var).pack(anchor="w", pady=3)

        ctk.CTkLabel(dialog, text="Start Time (DD/MM/YYYY HH:MM:SS)", font=(FONT, 12)).pack(pady=(5, 2))
        start_entry = ctk.CTkEntry(dialog, width=200)
        start_entry.pack()

        ctk.CTkLabel(dialog, text="End Time (DD/MM/YYYY HH:MM:SS)", font=(FONT, 12)).pack(pady=(5, 2))
        end_entry = ctk.CTkEntry(dialog, width=200)
        end_entry.pack()

        ctk.CTkLabel(dialog, text="Total Time (Auto-calculates, editable)", font=(FONT, 12)).pack(pady=(5, 2))
        total_entry = ctk.CTkEntry(dialog, width=200)
        total_entry.pack(pady=(0, 5))

        if is_edit:
            vals = self.tree.item(selected_item, "values")
            game_entry.insert(0, vals[0])
            start_entry.insert(0, vals[2])
            end_entry.insert(0, vals[3])
            total_entry.insert(0, vals[4])
        else:
            start_entry.insert(0, time.strftime("%d/%m/%Y %H:%M:%S"))

        def calculate_diff(*args):
            try:
                start_dt = datetime.strptime(start_entry.get(), "%d/%m/%Y %H:%M:%S")
                end_dt = datetime.strptime(end_entry.get(), "%d/%m/%Y %H:%M:%S")

                diff = end_dt - start_dt
                if diff.total_seconds() >= 0:
                    hours, remainder = divmod(int(diff.total_seconds()), 3600)
                    minutes, seconds = divmod(remainder, 60)

                    total_str = f"{hours:02}:{minutes:02}:{seconds:02}.00"
                    total_entry.delete(0, tk.END)
                    total_entry.insert(0, total_str)
            except ValueError:
                pass

        start_entry.bind("<KeyRelease>", calculate_diff)
        end_entry.bind("<KeyRelease>", calculate_diff)

        def save_entry():
            game_val = game_entry.get()
            selected_tags = [tag for tag, var in tag_vars.items() if var.get()]
            tags_val = ", ".join(selected_tags)

            start_val = start_entry.get()
            end_val = end_entry.get()
            total_val = total_entry.get()

            if is_edit:
                self.cursor.execute(
                    "UPDATE history SET game_name=?, tags=?, start_time=?, end_time=?, total_time=? WHERE id=?",
                    (game_val, tags_val, start_val, end_val, total_val, selected_item))
                self.conn.commit()
                self.load_history()
                self.status_label.configure(text="Entry updated!", text_color=GREEN)
            else:
                self.cursor.execute(
                    "INSERT INTO history (game_name, tags, start_time, end_time, total_time) VALUES (?, ?, ?, ?, ?)",
                    (game_val, tags_val, start_val, end_val, total_val))
                self.conn.commit()
                self.load_history()
                self.status_label.configure(text="Manual entry added!", text_color=GREEN)

            dialog.destroy()

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(pady=20)
        ctk.CTkButton(btn_frame, text="Save", command=save_entry, width=80).pack(side=tk.LEFT, padx=5)
        ctk.CTkButton(btn_frame, text="Cancel", command=dialog.destroy, width=80, **BTN_GREY).pack(side=tk.LEFT, padx=5)

        self.center_dialog(dialog)

    def delete_entry(self):
        selected_items = self.tree.selection()

        if not selected_items:
            self.status_label.configure(text="Select an entry to delete first.", text_color=RED)
            return

        selected_item = selected_items[0]

        confirm = messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this entry?")

        if confirm:
            self.cursor.execute("DELETE FROM history WHERE id=?", (selected_item,))
            self.conn.commit()

            self.tree.delete(selected_item)
            self.status_label.configure(text="Entry deleted successfully.", text_color=GREEN)
        else:
            self.status_label.configure(text="Deletion cancelled.", text_color=CYAN)

    def on_closing(self):
        if self.running or self.current_start_str != "--/--/---- --:--:--":
            dialog = ctk.CTkToplevel(self.root)
            dialog.title("Unsaved Time")
            add_header(dialog, "Unsaved Time")
            dialog.resizable(False, False)
            dialog.transient(self.root)
            dialog.grab_set()

            ctk.CTkLabel(dialog, text="You have an active timer or unsaved time.\nWhat would you like to do?", font=(FONT, 14)).pack(pady=20, padx=20)

            def save_and_exit():
                if self.running:
                    self.stop()
                self.save_to_table()
                self.root.destroy()

            def discard_and_exit():
                self.root.destroy()

            def cancel():
                dialog.destroy()

            btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
            btn_frame.pack(padx=20, pady=(0, 20))

            ctk.CTkButton(btn_frame, text="Save & Exit", command=save_and_exit, **BTN_GREEN).pack(side=tk.LEFT, padx=5)
            ctk.CTkButton(btn_frame, text="Discard & Exit", command=discard_and_exit, **BTN_RED).pack(side=tk.LEFT, padx=5)
            ctk.CTkButton(btn_frame, text="Cancel", command=cancel, **BTN_GREY).pack(side=tk.LEFT, padx=5)

            self.center_dialog(dialog)
        else:
            self.root.destroy()

    def __del__(self):
        if hasattr(self, 'conn'):
            self.conn.close()
        if hasattr(self, 'server'):
            self.server.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Check if it's a known command
        first_arg = sys.argv[1].lower()
        if first_arg not in ["start", "stop"]:
            # If not a command, treat as game name for the launcher
            game_name = " ".join(sys.argv[1:])
            cmd_args = ["launch", game_name]
        else:
            cmd_args = sys.argv[1:]

        cmd_data = json.dumps(cmd_args)

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect(('localhost', IPC_PORT))
                s.sendall(cmd_data.encode('utf-8'))
                s.recv(1024)
                print(f"Success: Command sent to running Game Time Manager.")
                sys.exit(0)
        except ConnectionRefusedError:
            root = ctk.CTk()
            # If it's a launch command, hide the main window initially
            if cmd_args[0] == "launch":
                root.withdraw()
            app = Game_Time_Manager(root, initial_cmd=cmd_data)
            root.mainloop()
    else:
        root = ctk.CTk()
        app = Game_Time_Manager(root)
        root.mainloop()