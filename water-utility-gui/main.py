#!/usr/bin/env python3

import shutil
import subprocess
from pathlib import Path

# Set project and script paths
PROJECT_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = PROJECT_DIR / "scripts"

# Menu options and their commands
MENU = {
    "1": ("Generate cryptographic keys", "crypto.sh", "generate"),
    "2": ("Create encrypted backup", "backup.sh", "create"),
    "3": ("List available backups", "backup.sh", "list"),
    "4": ("Verify newest backup", "backup.sh", "verify"),
    "5": ("Check operational data integrity", "incident.sh", "check"),
    "6": ("Simulate ransomware incident", "incident.sh", "simulate"),
    "7": ("Restore newest valid backup", "backup.sh", "restore"),
}


# Runs the selected Bash script
def run_script(script_name, command):
    script_path = SCRIPTS_DIR / script_name

    # Check if the script exists
    if not script_path.is_file():
        print(f"\nERROR: Missing script: {script_path}")
        return False

    try:
        result = subprocess.run(
            ["bash", str(script_path), command],
            cwd=PROJECT_DIR,
            text=True,
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        print(f"\nERROR: Could not run Bash: {exc}")
        return False

    # Display script output and errors
    if result.stdout.strip():
        print(result.stdout.rstrip())
    if result.returncode != 0:
        if result.stderr.strip():
            print(result.stderr.rstrip())
        print(f"Operation failed (exit code {result.returncode}).")
        return False
    if not result.stdout.strip():
        print("Operation completed successfully.")
    return True


# Display the main menu
def show_menu():
    print("\n" + "=" * 40)
    print(" WATER UTILITY SECURITY SYSTEM")
    print("=" * 40)
    for number, (description, _, _) in MENU.items():
        print(f" {number}. {description}")
    print(" 8. Exit")
    print("=" * 40)


def main():
    # Check if Bash is installed
    if shutil.which("bash") is None:
        print("ERROR: Bash was not found. Run this project in Linux or WSL.")
        return

    print("Water Utility Secure Backup — Classroom Simulation")
    print("Use only with the sample data provided in this project.")

    # Keep the menu running until the user exits
    while True:
        show_menu()
        try:
            choice = input("Select an option (1-8): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if choice == "8":
            print("Goodbye!")
            break

        # Check for invalid input
        if choice not in MENU:
            print("Invalid option. Please enter a number from 1 to 8.")
            continue

        # Ask for confirmation before modifying data
        if choice in ("6", "7"):
            action = "modify the sample pump file" if choice == "6" else "replace the sample data with a verified backup"
            try:
                answer = input(f"This will {action}. Continue? (y/N): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\nCancelled.")
                continue
            if answer != "y":
                print("Cancelled.")
                continue

        # Run the selected command
        _, script_name, command = MENU[choice]
        print()
        run_script(script_name, command)


if __name__ == "__main__":
    main()
