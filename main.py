import customtkinter as ctk
import yt_dlp
import os
import threading
import json
import sys
import datetime
from tkinter import messagebox, filedialog
from flask import Flask, request, jsonify
from flask_cors import CORS
import difflib
import re
from PIL import Image, ImageDraw
import shutil
import subprocess
import requests
import time
import pystray
from pystray import MenuItem as item

# --- Configuration & Persistence ---
SETTINGS_FILE = "settings.json"
HISTORY_FILE = "history.json"

DEFAULT_SETTINGS = {
    "download_path": os.path.join(os.path.expanduser("~"), "Desktop", "Music"),
    "mode": "Audio Only", 
    "video_quality": "Best", 
    "audio_quality": "320",
    "theme": "Dark"
}

# --- History Manager ---
class HistoryManager:
    def __init__(self):
        self.history = self.load_history()

    def load_history(self):
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r") as f:
                    return json.load(f)
            except:
                return []
        return []

    def save_history(self):
        try:
            with open(HISTORY_FILE, "w") as f:
                json.dump(self.history, f, indent=4)
        except Exception as e:
            print(f"Failed to save history: {e}")

    def add_entry(self, video_id, title):
        if not any(entry['id'] == video_id for entry in self.history):
            self.history.append({
                "id": video_id,
                "title": title,
                "timestamp": datetime.datetime.now().isoformat()
            })
            self.save_history()

    def is_duplicate(self, video_id, title, threshold=0.85):
        # 1. Check ID
        if any(entry.get('id') == video_id for entry in self.history):
            return True, "Video ID already in history"
        
        # 2. Check Fuzzy Title
        def clean(s):
            s = re.sub(r'\([^)]*\)', '', s)
            s = re.sub(r'\[[^]]*\]', '', s)
            return s.lower().strip()

        target_clean = clean(title)
        
        for entry in self.history:
            hist_title = entry.get('title', '')
            hist_clean = clean(hist_title)
            
            # Exact match
            if hist_title.lower() == title.lower():
                return True, f"Exact title match: {hist_title}"
                
            # Fuzzy match
            ratio = difflib.SequenceMatcher(None, target_clean, hist_clean).ratio()
            if ratio >= threshold:
                return True, f"Similar title found ({int(ratio*100)}%): {hist_title}"
                
        return False, None

history_manager = HistoryManager()

def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                return {**DEFAULT_SETTINGS, **json.load(f)}
        except:
            return DEFAULT_SETTINGS
    return DEFAULT_SETTINGS

def save_settings(settings):
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(settings, f, indent=4)
    except Exception as e:
        print(f"Failed to save settings: {e}")

# Global Settings
current_settings = load_settings()

# --- FFmpeg Check ---
def check_add_ffmpeg_path():
    import shutil
    if shutil.which("ffmpeg"):
        return
    possible_paths = [
        os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "WinGet", "Links"),
        os.path.join(os.environ["LOCALAPPDATA"], "Programs", "ffmpeg", "bin"),
        os.path.join("C:\\", "ffmpeg", "bin"),
    ]
    for p in possible_paths:
        if os.path.exists(os.path.join(p, "ffmpeg.exe")):
            print(f"Found ffmpeg at {p}, adding to PATH")
            os.environ["PATH"] += os.pathsep + p
            return

check_add_ffmpeg_path()

# --- Flask Server ---
server = Flask(__name__)
CORS(server)
app_instance = None

@server.route('/download', methods=['POST'])
def download_api():
    data = request.json
    url = data.get('url')
    
    # Flags from Extension
    is_auto = data.get('isAuto', False)
    check_dupes = data.get('checkDuplicates', True)
    skip_mashups = data.get('skipMashups', False)
    skip_long = data.get('skipLong', False)
    
    if not url:
        return jsonify({"error": "No URL provided"}), 400
    
    if app_instance:
        # Pre-check logic requires metadata
        if is_auto and (check_dupes or skip_mashups or skip_long):
            try:
                # Extract Info (Fast)
                with yt_dlp.YoutubeDL({'quiet': True, 'noplaylist': True}) as ydl:
                    info = ydl.extract_info(url, download=False)
                    title = info.get('title', '')
                    duration = info.get('duration', 0)
                    video_id = info.get('id', '')
                
                # 1. Mashup Check
                if skip_mashups and "mashup" in title.lower():
                    app_instance.log(f"Skipped: Mashup detected in '{title}'")
                    return jsonify({"success": True, "status": "Skipped (Mashup)"}), 200

                # 2. Duration Check (10 mins = 600 seconds)
                if skip_long and duration > 600:
                    app_instance.log(f"Skipped: Duration {duration}s > 600s")
                    return jsonify({"success": True, "status": "Skipped (Too Long)"}), 200

                # 3. Duplicate Check (History based)
                if check_dupes:
                    is_dupe, reason = history_manager.is_duplicate(video_id, title)
                    if is_dupe:
                        app_instance.log(f"Skipped: {reason}")
                        return jsonify({"success": True, "status": "Skipped (Duplicate)", "reason": reason}), 200
                        
                # If we pass checks, add to history NOW so subsequent fast-clicks are caught
                # Alternatively, add it in the thread start. I'll add it here for safety.
                history_manager.add_entry(video_id, title)

            except Exception as e:
                print(f"Pre-check failed: {e}")
                # If checks fail (e.g. network error getting info), we might want to fail safe or just proceed?
                # Proceeding is the standard behavior, but logging the error.
        
        # If manual, we might still want duplicate checks? 
        # The user's request implies "automatic" behavior modification mainly, but "option to skip..." sounds universal.
        # But usually 'Skip Mashup' fits 'Auto' better. 
        # If I click manually, I probably WANT it.
        # So sticking to `if is_auto` for the hard skips is safe. 
        # BUT the duplicate check logic for manual? "Check duplicates... when a link is sent".
        # If I manually click download, and it's a dupe, I might want to know.
        # Let's apply Dupes check to manual too? 
        # Actually existing code applied `check_dupes` only if `is_auto` in the previous step.
        # Let's keep these filters for Auto mainly, as that's where "skipping" makes sense without user intervention.
        # If a user Manually clicks, they override filters ideally.

        app_instance.queue_download(url)
        return jsonify({"status": "Download started"}), 200
    else:
        return jsonify({"error": "App not ready"}), 503

@server.route('/check', methods=['POST'])
def check_status_api():
    data = request.json
    video_id = data.get('videoId')
    title = data.get('title', '')
    
    if not video_id:
        return jsonify({"error": "No Video ID provided"}), 400
        
    # Check if ID exists OR if Title matches (fuzzy)
    # The extension should send the title now.
    is_downloaded, reason = history_manager.is_duplicate(video_id, title)
    
    return jsonify({"is_downloaded": is_downloaded, "reason": reason}), 200

def run_server():
    try:
        server.run(port=5000, debug=False, use_reloader=False)
    except:
        pass

# --- Main Application ---
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

    # This class manages the UI row for a single download
class DownloadItem(ctk.CTkFrame):
    def __init__(self, master, url, **kwargs):
        super().__init__(master, **kwargs)
        self.url = url
        
        # Layout
        self.grid_columnconfigure(0, weight=1)
        
        # Title / URL Label
        self.lbl_title = ctk.CTkLabel(self, text=f"Initializing: {url}", anchor="w", font=ctk.CTkFont(size=12, weight="bold"))
        self.lbl_title.grid(row=0, column=0, padx=10, pady=(5,0), sticky="ew")
        
        # Status Label
        self.lbl_status = ctk.CTkLabel(self, text="Waiting...", anchor="e", font=ctk.CTkFont(size=11), text_color="gray")
        self.lbl_status.grid(row=0, column=1, padx=10, pady=(5,0), sticky="e")
        
        # Progress Bar
        self.progress = ctk.CTkProgressBar(self, height=8)
        self.progress.grid(row=1, column=0, columnspan=2, padx=10, pady=(5,10), sticky="ew")
        self.progress.set(0)

    def update_progress(self, val):
        self.progress.set(val)

    def update_status(self, text, color=None):
        self.lbl_status.configure(text=text)
        if color:
            self.lbl_status.configure(text_color=color)

    def set_title(self, title):
        # Truncate if too long? For now just set it.
        self.lbl_title.configure(text=title)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        global app_instance
        app_instance = self
        
        # Hide initially for System Tray startup - use after(0) to ensure it applies after mainloop start
        self.after(0, lambda: self.withdraw())

        self.protocol('WM_DELETE_WINDOW', self.hide_window)

        self.title("NeuroConvert v2 | Advanced Video Audio Engine")
        self.geometry("900x700") # Increased height for list
        
        # Grid Layout
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Main Container
        self.tab_view = ctk.CTkTabview(self)
        self.tab_view.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        
        self.tab_dashboard = self.tab_view.add("DASHBOARD")
        self.tab_console = self.tab_view.add("CONSOLE LOGS")
        self.tab_settings = self.tab_view.add("SETTINGS")
        
        self.setup_dashboard()
        self.setup_console()
        self.setup_settings()
        
        # Footer branding
        self.footer = ctk.CTkLabel(self, text="Developed by Mubeen Meer & Co", 
                                 font=ctk.CTkFont(size=12, weight="bold"), text_color="gray")
        self.footer.grid(row=1, column=0, pady=(0, 10))
        
        self.log("System Initialized. Ready for operations.")

    def setup_dashboard(self):
        self.tab_dashboard.grid_columnconfigure(0, weight=1)
        self.tab_dashboard.grid_rowconfigure(3, weight=1) # The list should expand
        
        # Header with Minimize Button
        header_frame = ctk.CTkFrame(self.tab_dashboard, fg_color="transparent")
        header_frame.grid(row=0, column=0, pady=(20, 10), sticky="ew")
        header_frame.grid_columnconfigure(0, weight=1)

        self.lbl_head = ctk.CTkLabel(header_frame, text="Video Conversion Engine", 
                                   font=ctk.CTkFont(size=28, weight="bold", family="Roboto"))
        self.lbl_head.grid(row=0, column=0)
        
        # Minimize to Tray Button
        self.btn_minimize = ctk.CTkButton(header_frame, text="▼", width=30, height=30,
                                        command=self.hide_window,
                                        font=ctk.CTkFont(size=14, weight="bold"),
                                        fg_color="#333333", hover_color="#555555")
        self.btn_minimize.grid(row=0, column=1, padx=(0, 20), sticky="e")
        
        # URL Input
        self.entry_url = ctk.CTkEntry(self.tab_dashboard, placeholder_text="Enter Secure Video Link...", 
                                    height=50, font=ctk.CTkFont(size=14))
        self.entry_url.grid(row=1, column=0, padx=50, pady=(10, 10), sticky="ew")
        
        # Action Button
        self.btn_convert = ctk.CTkButton(self.tab_dashboard, text="ADD TO QUEUE", 
                                       command=self.trigger_manual_download,
                                       height=40, font=ctk.CTkFont(size=14, weight="bold"),
                                       fg_color="#00ADB5", hover_color="#007F85")
        self.btn_convert.grid(row=2, column=0, padx=100, pady=(0, 20), sticky="ew")
        
        # Download List (Scrollable)
        self.scroll_downloads = ctk.CTkScrollableFrame(self.tab_dashboard, label_text="Active Processes")
        self.scroll_downloads.grid(row=3, column=0, padx=20, pady=10, sticky="nsew")

    def setup_console(self):
        self.tab_console.grid_columnconfigure(0, weight=1)
        self.tab_console.grid_rowconfigure(0, weight=1)
        
        self.console_text = ctk.CTkTextbox(self.tab_console, font=ctk.CTkFont(family="Consolas", size=12),
                                         text_color="#00FF00", fg_color="black")
        self.console_text.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        self.console_text.configure(state="disabled")

    def setup_settings(self):
        self.tab_settings.grid_columnconfigure(1, weight=1)
        
        # Output Path
        ctk.CTkLabel(self.tab_settings, text="Output Directory:").grid(row=0, column=0, padx=20, pady=20, sticky="w")
        self.entry_path = ctk.CTkEntry(self.tab_settings)
        self.entry_path.insert(0, current_settings["download_path"])
        self.entry_path.grid(row=0, column=1, padx=20, pady=20, sticky="ew")
        self.btn_browse = ctk.CTkButton(self.tab_settings, text="Browse", width=100, command=self.browse_folder)
        self.btn_browse.grid(row=0, column=2, padx=20, pady=20)
        
        # Mode Selection
        ctk.CTkLabel(self.tab_settings, text="Operation Mode:").grid(row=1, column=0, padx=20, pady=20, sticky="w")
        self.combo_mode = ctk.CTkComboBox(self.tab_settings, values=["Audio Only", "Video + Audio"])
        self.combo_mode.set(current_settings["mode"])
        self.combo_mode.grid(row=1, column=1, padx=20, pady=20, sticky="w")
        
        # Audio Quality
        ctk.CTkLabel(self.tab_settings, text="Audio Bitrate (kbps):").grid(row=2, column=0, padx=20, pady=20, sticky="w")
        self.combo_audio_quality = ctk.CTkComboBox(self.tab_settings, values=["128", "192", "320"])
        self.combo_audio_quality.set(current_settings["audio_quality"])
        self.combo_audio_quality.grid(row=2, column=1, padx=20, pady=20, sticky="w")

        # Video Quality
        ctk.CTkLabel(self.tab_settings, text="Video Quality (Max):").grid(row=3, column=0, padx=20, pady=20, sticky="w")
        self.combo_video_quality = ctk.CTkComboBox(self.tab_settings, values=["Best", "1080p", "720p", "480p"])
        self.combo_video_quality.set(current_settings["video_quality"])
        self.combo_video_quality.grid(row=3, column=1, padx=20, pady=20, sticky="w")
        
        # Save Button
        self.btn_save = ctk.CTkButton(self.tab_settings, text="Apply Configuration", command=self.apply_settings,
                                    fg_color="green", hover_color="darkgreen")
        self.btn_save.grid(row=4, column=1, pady=(40, 10))

        # Restart Button
        self.btn_restart = ctk.CTkButton(self.tab_settings, text="Restart App", command=self.restart_app,
                                       fg_color="orange", hover_color="darkorange")
        self.btn_restart.grid(row=5, column=1, pady=10)

        # Update Button
        self.btn_update = ctk.CTkButton(self.tab_settings, text="Check for Updates", command=self.check_update,
                                      fg_color="#3B8ED0", hover_color="#36719F")
        self.btn_update.grid(row=6, column=1, pady=10)

    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.entry_path.delete(0, "end")
            self.entry_path.insert(0, folder)

    def apply_settings(self):
        global current_settings
        current_settings["download_path"] = self.entry_path.get()
        current_settings["mode"] = self.combo_mode.get()
        current_settings["audio_quality"] = self.combo_audio_quality.get()
        current_settings["video_quality"] = self.combo_video_quality.get()
        save_settings(current_settings)
        self.log(f"Configuration Updated. Mode: {current_settings['mode']}")
        messagebox.showinfo("System", "Settings Saved Successfully.")

    def log(self, message):
        self.after(0, lambda: self._log_internal(message))

    def _log_internal(self, message):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        full_msg = f"[{timestamp}] {message}\n"
        self.console_text.configure(state="normal")
        self.console_text.insert("end", full_msg)
        self.console_text.see("end")
        self.console_text.configure(state="disabled")

    def queue_download(self, url):
        # API calls this. We don't touch the manual entry field.
        self.after(0, lambda: self._start_download_internal(url))

    def trigger_manual_download(self):
        # Button calls this.
        url = self.entry_url.get()
        if not url:
            return
        self.entry_url.delete(0, "end")
        self._start_download_internal(url)

    def _start_download_internal(self, url):
        if not url:
            self.log("Error: No Input Detected.")
            return

        # Create UI Item
        item_ui = DownloadItem(self.scroll_downloads, url)
        item_ui.pack(fill="x", padx=5, pady=5)
        
        # Start Thread
        threading.Thread(target=self.download_process, args=(url, item_ui), daemon=True).start()

    def download_process(self, url, item_ui):
        self.log(f"Starting Process for: {url}")
        
        path = current_settings["download_path"]
        quality_audio = current_settings["audio_quality"]
        mode = current_settings["mode"]
        quality_video = current_settings["video_quality"]
        
        def progress_hook(d):
            if d['status'] == 'downloading':
                try:
                    p = d.get('_percent_str', '0%').replace('%','')
                    percent_val = float(p) / 100
                    status_text = f"Downloading: {d.get('_percent_str')}"
                    
                    self.after(0, lambda: item_ui.update_progress(percent_val))
                    self.after(0, lambda: item_ui.update_status(status_text, "cyan"))
                except:
                    pass
            elif d['status'] == 'finished':
                self.after(0, lambda: item_ui.update_status("Processing Artifact...", "orange"))
                self.log(f"Download Complete for {url}. Finalizing...")

        # Base Options for Metadata
        ydl_opts = {
            'outtmpl': os.path.join(path, '%(title)s.%(ext)s'),
            'progress_hooks': [progress_hook],
            'noplaylist': True,
            'writethumbnail': True,
            'addmetadata': True, # Embed Metadata
            'postprocessors': [{'key': 'EmbedThumbnail'}, {'key': 'FFmpegMetadata'}],
        }

        if mode == "Audio Only":
            # self.log("Mode: Audio Extraction (MP3)") # Reduce spam
            ydl_opts.update({
                'format': 'bestaudio/best',
                'postprocessors': [
                    {'key': 'FFmpegExtractAudio','preferredcodec': 'mp3','preferredquality': quality_audio},
                    {'key': 'EmbedThumbnail'},
                    {'key': 'FFmpegMetadata'},
                ],
            })
        else:
            # self.log(f"Mode: Video Retention (MP4) - Quality: {quality_video}")
            if quality_video == "Best":
                format_str = f"bestvideo+bestaudio/best"
            elif quality_video == "1080p":
                format_str = f"bestvideo[height<=1080]+bestaudio/best[height<=1080]"
            elif quality_video == "720p":
                format_str = f"bestvideo[height<=720]+bestaudio/best[height<=720]"
            else: # 480p
                format_str = f"bestvideo[height<=480]+bestaudio/best[height<=480]"
                
            ydl_opts.update({
                'format': format_str,
                'merge_output_format': 'mp4',
            })

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                title = info.get('title', 'Unknown')
                self.after(0, lambda: item_ui.set_title(title))
                
                ydl.download([url])
            
            self.after(0, lambda: self.finish_success(item_ui))
        except Exception as e:
            self.after(0, lambda: self.finish_error(item_ui, str(e)))

    def finish_success(self, item_ui):
        item_ui.update_status("Complete", "green")
        item_ui.update_progress(1)
        # self.log("Operation Successful.") # Reduce spam

    def finish_error(self, item_ui, error):
        self.log(f"CRITICAL ERROR: {error}")
        item_ui.update_status("Failed", "red")
        item_ui.update_progress(0)

    def hide_window(self):
        self.withdraw()
        
    def show_window(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def restart_app(self):
        self.log("System Restart Initiated...")
        try:
            if tray_icon:
                tray_icon.stop()
            server.shutdown() # Flask cleanup if possible
        except:
            pass
        
        # Give a moment for threads to close
        self.after(1000, lambda: os.execl(sys.executable, sys.executable, *sys.argv))

    def check_update(self):
        self.log("Checking for updates...")
        threading.Thread(target=self._update_process, daemon=True).start()

    def _update_process(self):
        # UPDATE THIS URL TO YOUR GIST/REPO RAW BASE URL
        # Example: "https://raw.githubusercontent.com/YourUser/Repo/main/"
        UPDATE_BASE_URL = "https://raw.githubusercontent.com/MubeenMeer/NeuroConverter/main/"
        
        try:
            # 1. Check version/manifest (using timestamp or version file, here we just force check signature)
            # In a real app, check version.json first. For now, we try to download main.py and see if it differs?
            # Or simplified: Just download files.
            
            self.log_safe("Connecting to update server...")
            
            # List of files to update
            files_to_sync = [
                ("main.py", "main.py"),
                ("extension/background.js", "extension/background.js"),
                ("extension/content.js", "extension/content.js"),
                ("extension/manifest.json", "extension/manifest.json")
            ]
            
            updated_count = 0
            
            for remote_path, local_path in files_to_sync:
                url = UPDATE_BASE_URL + remote_path
                self.log_safe(f"Syncing: {remote_path}...")
                
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    with open(local_path, "wb") as f:
                        f.write(response.content)
                    updated_count += 1
                else:
                    self.log_safe(f"Failed to fetch {remote_path} (Status: {response.status_code})")

            # Check if we actually got something. 
            # Note: If 404s occurred (e.g. repo doesn't exist yet), we warn.
            if updated_count > 0:
                self.log_safe("Update Downloaded. Restarting System...")
                messagebox.showinfo("Update", "Update completed successfully. The application will now restart.")
                self.after(0, self.restart_app)
            else:
                 self.log_safe("No updates found or connection failed.")
                 messagebox.showwarning("Update", "Could not verify updates. Check internet or source configuration.")

        except Exception as e:
            self.log_safe(f"Update Failed: {str(e)}")
            self.after(0, lambda: messagebox.showerror("Update Error", str(e)))

    def log_safe(self, message):
         self.after(0, lambda: self._log_internal(message))

    def quit_app(self):
        self.destroy()
        if tray_icon:
            tray_icon.stop()
        sys.exit()

def create_image():
    # Generate a simple icon image
    width = 64
    height = 64
    color1 = "#00ADB5"
    color2 = "white"
    
    image = Image.new('RGB', (width, height), color1)
    dc = ImageDraw.Draw(image)
    dc.rectangle(
        (width // 2, 0, width, height // 2),
        fill=color2)
    dc.rectangle(
        (0, height // 2, width // 2, height),
        fill=color2)
        
    return image

tray_icon = None

def setup_tray(app):
    global tray_icon
    
    def on_open(icon, item):
        app.after(0, app.show_window)
        
    def on_quit(icon, item):
        app.after(0, app.quit_app)

    image = create_image()
    menu = (item('Open Converter', on_open, default=True), item('Quit', on_quit))
    tray_icon = pystray.Icon("name", image, "Video Converter", menu)
    tray_icon.run()

if __name__ == "__main__":
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    
    app = App()
    
    # Run tray icon in main thread (blocking) so we need to run tkinter in a separate way or 
    # run tray in a thread. pystray documentation says run() blocks.
    # Typically tkinter mainloop blocks too.
    # Standard way: Run tray in a separate thread OR run pystray detached if supported.
    # Check pystray docs: tray_icon.run_detached() is not standard.
    # However, tkinter needs to be the main thread usually.
    # Converting to: App (Tk) main thread, Tray in background thread.
    
    # Actually, simpler: 
    # Start Tray in a thread.
    import threading
    
    tray_thread = threading.Thread(target=lambda: setup_tray(app), daemon=True)
    tray_thread.start()
    
    app.mainloop()
