# 🛠️ Tools and Scripts Registry

This document serves as a central registry for all automation tools, scripts, and key components within the Unified Data Organization and Automation Framework.

---

## Data Management & Ingestion

| Tool/Script         | Language/Type | Purpose                                                                 |
| ------------------- | ------------- | ----------------------------------------------------------------------- |
| **File Ingestors**  | Python        | Scripts to pull data from various sources (email, cloud, local dirs).   |
| **File Crawler**    | Python        | Scans directories for new or modified files to be processed.            |
| **Deduplicator**    | Python        | Identifies and handles duplicate files based on content hashes.         |
| **Mount Logic**     | Shell/Ansible | Scripts to reliably mount network shares (NAS, iCloud) for ingestion.   |

---

## Storage & Backup (ZFS)

| Tool/Script                   | Language/Type | Purpose                                                                 |
| ----------------------------- | ------------- | ----------------------------------------------------------------------- |
| `auto_create_zfs_pools.sh`    | Shell         | Automates the creation and configuration of ZFS storage pools.          |
| **ZFS Snapshot Script**       | Python/Shell  | Manages the creation and rotation of ZFS snapshots for backups.         |
| **ZFS Scrub Script**          | Shell         | Initiates and monitors ZFS scrub operations to ensure data integrity.   |
| **Telegram Alerter**          | Python        | Sends health checks, status reports, and error alerts to Telegram.      |
| **Log Viewer**                | Flask Web App | A simple web interface to view system, backup, and ZFS logs.            |

---

## AI & Automation Engine

| Tool/Script                   | Language/Type | Purpose                                                                 |
| ----------------------------- | ------------- | ----------------------------------------------------------------------- |
| **AI Feedback Loop**          | Python        | The core engine managing the AI's Plan-Do-Check-Act cycle.              |
| **Script Runner**             | Python        | Securely executes scripts and commands on behalf of the AI agent.       |
| **Result Parser**             | Python        | Interprets the output (stdout, stderr, exit codes) of executed tasks.   |
| **Self-Corrector**            | Python        | Analyzes failures and attempts corrective actions based on predefined logic. |
| **JSON Status Emitter**       | Python/Flask  | Provides a machine-readable JSON endpoint for the "Thinking Window."    |

---

## Content Processing

| Tool/Script                   | Language/Type | Purpose                                                                 |
| ----------------------------- | ------------- | ----------------------------------------------------------------------- |
| **Smart Transcribe App**      | Flask Web App | A UI for uploading audio/video for transcription (STT) via Whisper.     |
| **MP3 Generator (TTS)**       | Python        | Converts text to speech using a TTS engine like ElevenLabs.             |
| **Auto-Tag Functions**        | Python/OpenQM | Functions to automatically parse and tag content with relevant metadata.  |
| **Obsidian Sync**             | Shell/Python  | Script to synchronize the OpenQM database with the Obsidian vault.      |

---

## Database Interaction (OpenQM)

| Tool/Script | Language/Type | Purpose |
|-------------|--------------|---------|
| `qm_connection.py` | Python | Context-manager wrapper around the QM TCP client protocol. |
| `qm_tools.py` | Python | High-level CRUD/search helpers that store JSON in QM files. |
| `qm_cli.py` | Python CLI | Command-line utility to add/get/update/delete/search records. |
| `JPARSE` | OpenQM Basic | A subroutine for parsing and handling JSON data within OpenQM. |
| `!CALLHTTP` | OpenQM Basic | A subroutine for making HTTP requests from within the OpenQM database. |

| Tool/Script                   | Language/Type | Purpose                                                                 |
| ----------------------------- | ------------- | ----------------------------------------------------------------------- |
| `JPARSE`                      | OpenQM Basic  | A subroutine for parsing and handling JSON data within OpenQM.          |
| `!CALLHTTP`                   | OpenQM Basic  | A subroutine for making HTTP requests from within the OpenQM database.  |
