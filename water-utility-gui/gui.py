#!/usr/bin/env python3

import os
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

# Optional drag-and-drop support
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:
    DND_FILES = None
    TkinterDnD = None

# Project paths and monitoring interval
ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"
SAMPLE = (ROOT / "data").resolve()
POLL_MS = 10_000

# Available actions and their commands
OPERATIONS = {
    "Generate keys": ("crypto.sh", "generate"),
    "Create backup": ("backup.sh", "create"),
    "List backups": ("backup.sh", "list"),
    "Verify backup": ("backup.sh", "verify"),
    "Check changes": ("incident.sh", "check"),
    "Restore backup": ("backup.sh", "restore"),
    "Simulate incident": ("incident.sh", "simulate"),
}


class BackupGUI:
    def __init__(self, root):
        # Set up the main window
        self.root = root
        self.root.title("Water Utility Backup & Integrity Monitor")
        self.root.geometry("760x585")
        self.root.minsize(600, 500)
        self.folder = tk.StringVar(value=str(SAMPLE))
        self.monitor = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Select a folder, then create its first backup.")
        self.busy = False
        self.last_monitor_result = None
        self.buttons = []

        frame = ttk.Frame(root, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Water Utility Security System", font=("Arial", 17, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Classroom demo • Files are checked against your most recent verified backup").pack(anchor="w", pady=(2, 16))

        # Folder selection area
        folder_frame = ttk.LabelFrame(frame, text="Folder to monitor", padding=12)
        folder_frame.pack(fill="x")
        self.drop = ttk.Label(
            folder_frame,
            text="Drop a folder here  •  or use Browse",
            anchor="center",
            relief="ridge",
            padding=16,
        )
        self.drop.pack(fill="x")

        # Enable drag-and-drop if available
        if TkinterDnD is not None:
            self.drop.drop_target_register(DND_FILES)
            self.drop.dnd_bind("<<Drop>>", self.on_drop)
        else:
            self.drop.configure(text="Drag-and-drop requires tkinterdnd2. Browse works now.")

        path_row = ttk.Frame(folder_frame)
        path_row.pack(fill="x", pady=(10, 0))
        ttk.Entry(path_row, textvariable=self.folder, state="readonly").pack(side="left", fill="x", expand=True)
        ttk.Button(path_row, text="Browse...", command=self.choose_folder).pack(side="left", padx=(8, 0))

        # Create the action buttons
        controls = ttk.LabelFrame(frame, text="Actions", padding=12)
        controls.pack(fill="x", pady=(12, 0))
        actions = list(OPERATIONS)
        for col in range(3):
            controls.columnconfigure(col, weight=1)
        for i, name in enumerate(actions):
            button = ttk.Button(controls, text=name, command=lambda action=name: self.run_action(action))
            button.grid(row=i // 3, column=i % 3, sticky="ew", padx=4, pady=4)
            self.buttons.append(button)

        # Automatic monitoring controls
        monitor_row = ttk.Frame(frame)
        monitor_row.pack(fill="x", pady=(12, 4))
        ttk.Checkbutton(monitor_row, text="Automatically check every 10 seconds", variable=self.monitor,
                        command=self.monitor_toggled).pack(side="left")
        ttk.Label(monitor_row, text="(Create a backup first)").pack(side="left", padx=10)
        ttk.Label(frame, textvariable=self.status, wraplength=700, font=("Arial", 10, "bold")).pack(anchor="w", pady=(2, 8))

        # Activity log
        log_frame = ttk.LabelFrame(frame, text="Activity log", padding=7)
        log_frame.pack(fill="both", expand=True)
        self.log = scrolledtext.ScrolledText(log_frame, height=11, wrap="word", state="disabled", font=("Consolas", 10))
        self.log.pack(fill="both", expand=True)
        self.write_log("Ready. The selected folder is only read during checks and backups.")
        self.root.after(POLL_MS, self.poll)

    # Add a message to the activity log
    def write_log(self, message):
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"[{stamp}] {message.rstrip()}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    # Validate the selected folder
    def use_folder(self, path):
        candidate = Path(path).expanduser()
        if not candidate.is_dir() or candidate.is_symlink():
            messagebox.showerror("Invalid folder", "Please select an existing folder (not a symbolic link).")
            return
        selected = candidate.resolve()

        # Prevent access to protected project folders
        if selected == ROOT or selected in ROOT.parents or selected in (ROOT / "backups", ROOT / "keys", ROOT / "restored"):
            messagebox.showerror("Invalid folder", "Select a data folder, not the project or its protected directories.")
            return
        if any(parent in selected.parents for parent in (ROOT / "backups", ROOT / "keys", ROOT / "restored")):
            messagebox.showerror("Invalid folder", "You cannot monitor the project's backup or key storage.")
            return

        self.folder.set(str(selected))
        self.last_monitor_result = None
        self.write_log(f"Selected folder: {selected}")
        self.status.set("Folder selected. Create a backup to establish an integrity baseline.")

    # Handle dropped folders
    def on_drop(self, event):
        try:
            paths = self.root.tk.splitlist(event.data)
        except tk.TclError:
            paths = (event.data,)
        if paths:
            self.use_folder(paths[0])

    # Open the folder browser
    def choose_folder(self):
        choice = filedialog.askdirectory(initialdir=self.folder.get(), title="Choose a folder to monitor")
        if choice:
            self.use_folder(choice)

    # Enable or disable automatic checks
    def monitor_toggled(self):
        self.last_monitor_result = None
        self.write_log("Automatic integrity checks " + ("enabled." if self.monitor.get() else "disabled."))

    # Check for changes every 10 seconds when enabled
    def poll(self):
        if self.monitor.get() and not self.busy:
            self.run_action("Check changes", automatic=True)
        self.root.after(POLL_MS, self.poll)

    # Run the selected action
    def run_action(self, action, automatic=False):
        if self.busy:
            return

        # Check system requirements
        if sys.platform == "win32":
            messagebox.showerror("Linux/WSL required", "Run this GUI with Python in Linux or WSLg. Windows-native Bash paths are not supported.")
            return
        if shutil.which("bash") is None:
            messagebox.showerror("Bash not found", "This project requires Bash, OpenSSL and GNU coreutils.")
            return
        path = Path(self.folder.get())
        if not path.is_dir():
            messagebox.showerror("Folder missing", "The selected folder no longer exists.")
            return

        # Limit incident simulation to sample data
        if action == "Simulate incident" and path.resolve() != SAMPLE:
            messagebox.showinfo("Sample data only", "The incident simulation can only modify the provided sample data folder.")
            return

        # Confirm actions that modify files
        if not automatic and action == "Simulate incident":
            if not messagebox.askyesno("Simulate incident?", "This will overwrite the INCLUDED sample pump_config.txt. Continue?"):
                return
        if not automatic and action == "Restore backup":
            destination = "the original sample data" if path.resolve() == SAMPLE else "a separate folder inside the project's restored/ directory"
            if not messagebox.askyesno("Recover backup?", f"Verified files will be restored to {destination}. Continue?"):
                return

        # Disable buttons while an action is running
        script, command = OPERATIONS[action]
        self.busy = True
        self.status.set(f"Running: {action}...")
        for button in self.buttons:
            button.configure(state="disabled")

        # Pass the selected folder to the Bash script
        env = os.environ.copy()
        env["WATER_DATA_DIR"] = str(path.resolve())

        # Run the script without freezing the GUI
        threading.Thread(target=self.worker, args=(script, command, env, action, automatic), daemon=True).start()

    # Execute the Bash script
    def worker(self, script, command, env, action, automatic):
        try:
            result = subprocess.run(
                ["bash", str(SCRIPTS / script), command],
                cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, check=False,
            )
            code, output = result.returncode, result.stdout.strip()
        except OSError as exc:
            code, output = 1, str(exc)
        self.root.after(0, lambda: self.finish(code, output, action, automatic))

    # Update the GUI after the script finishes
    def finish(self, code, output, action, automatic):
        self.busy = False
        for button in self.buttons:
            button.configure(state="normal")

        # Display integrity check results
        if action == "Check changes":
            ok = code == 0
            self.status.set("Integrity OK: no changes detected." if ok else "Integrity alert: files changed or no verified baseline is available.")

            # Avoid repeating automatic log messages
            if not automatic or self.last_monitor_result != ok:
                self.write_log(f"{action}: {'OK' if ok else 'FAILED'}\n{output}")
            self.last_monitor_result = ok
        else:
            self.status.set(f"{action}: {'successful' if code == 0 else 'failed'}")
            self.write_log(f"{action}: {'OK' if code == 0 else 'FAILED'}\n{output}")
            self.last_monitor_result = None


# Start the GUI
def main():
    tk_root = TkinterDnD.Tk() if TkinterDnD is not None else tk.Tk()
    BackupGUI(tk_root)
    tk_root.mainloop()


if __name__ == "__main__":
    main()
