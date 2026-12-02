# Water Utility Security System — small GUI

This classroom demonstration uses Python for the interface and Bash/OpenSSL for
AES-256-CBC backup encryption, SHA-256 integrity monitoring, HMAC-SHA256 and
RSA signatures. It is not a production backup or ransomware protection system.

## Starting the GUI

Run on a Linux desktop or in **WSLg** with a GUI display and the Linux versions
of Bash, GNU coreutils, `tar`, `find`, and OpenSSL available.

```bash
sudo apt install python3-tk openssl
python3 -m pip install tkinterdnd2   # optional; enables drag and drop
python3 gui.py
```

On Debian/Ubuntu with externally-managed Python packages, install
`tkinterdnd2` in a Python virtual environment instead. If not installed, the
GUI still works with **Browse...**, without drag-and-drop.

1. Select or drag a **small test folder**. Nested regular files work; symlinks
   and special files are unsupported.
2. Click **Generate keys** only the first time.
3. Click **Create backup** to establish a signed, authenticated baseline.
4. Click **Check changes**, or enable checks every 10 seconds.
5. Modify, add or delete a test file and check again. To accept legitimate
   changes, create another backup.
6. Click **Restore backup** to decrypt the newest valid backup. For a user-selected
   folder, recovery is written to a **separate folder** under `restored/` and
   does **not** overwrite its files. For the included `data/` sample, recovery
   restores the original sample files in-place.

**Simulate incident** is only enabled for the supplied `data/` sample; it never
intentionally modifies folders selected by drag-and-drop.

## Files

- `gui.py` — optional drag-and-drop Tkinter GUI, no Python crypto dependencies
- `main.py` — original terminal menu, still works on the sample data
- `scripts/crypto.sh` — encryption, hashing, HMAC and RSA operations
- `scripts/backup.sh` — backup, verification and recovery of a selected folder
- `scripts/incident.sh` — integrity checks and sample-only incident simulation
- `data/` — sample files; `keys/`, `backups/` and `restored/` are created at runtime

Each monitored folder gets its own backup collection, keyed by its absolute
path, so backups from one folder are not accidentally restored from another.

## Important limitations

- The key files reside locally and are not protected against compromise of
  the machine. Store the project in a safe location, not in the selected folder.
- A signed backup is not necessarily **clean** if taken after an incident.
- Polling compares content/filenames against the latest verified backup. It
  does not detect transient modifications occurring between checks.
- The sample `data/` restore overwrites existing sample files; other restores
  write to a separate location. No destructive file-encryption simulation is
  used.
- Backup creation is not an atomic snapshot: do not edit files during backup.
- HMAC key material is exposed in process arguments when OpenSSL runs. This is
  acceptable only as a teaching simplification, not a production design.
- No support for symlinks, special files, file permissions as integrity targets,
  hidden key vaults, cross-machine backups or granular authorization.
