#  Kanban Progress Tracker

This board tracks the progress of the Unified Data Organization and Automation Framework, based on the `pmd.md`.

---

## Phase 1: Foundations (July 2025 - Aug 2025)

> Goal: reliable storage, automated ingestion, basic monitoring.

### To Do

- [ ] **Data Consolidation:**
  - [x] Develop file ingestors for various sources (email, docs, etc.).
  - [x] Create a file crawler and deduplication script.
  - [ ] Mounting logic:
    - [ ] Decide mount points and naming convention (`/mnt/icloud`, `/mnt/nas`)
    - [ ] Create fstab or autofs entries for iCloud Drive via `icloudpd` or `rclone`
    - [ ] Write `mount_nas.sh` using `sshfs`/`cifs` with credential file
    - [ ] Add health-check script to verify mounts and auto-remount
    - [ ] Unit-test: simulate network drop and ensure auto-remount triggers
- [ ] **OpenQM Database Integration:**
  - [ ] **Server Provisioning:**
    - [ ] Create Proxmox VM template with Ubuntu + OpenQM installed
    - [ ] Expose TCP port 4243; configure firewall rules
    - [ ] Enable daily VM snapshot in Proxmox
  - [ ] **Account & File Setup:**
    - [ ] Create account `datastore` and default QM files (`DOCUMENTS`, `MEDIA`, `TRANSCRIPTS`, `TAGS`)
    - [ ] Write `setup_qm_files.qm` script to auto-create missing files
  - [ ] **Security:**
    - [ ] Generate dedicated user `qmuser` with restricted privileges
    - [ ] Store credentials in Bitwarden; update `qm_config.json` via env vars
    - [ ] Optionally enable SSH tunnel recipe for off-LAN access
  - [ ] **Python Client Toolkit:**
    - [x] Baseline modules (`qm_connection`, `qm_tools`, `qm_cli`)
    - [ ] Add context-manager retry/back-off logic
    - [ ] Implement bulk insert API reading from CSV/JSON
    - [ ] Unit tests with `pytest` using a local QM Docker container
  - [ ] **Server-Side Routines:**
    - [ ] Port `JPARSE` routine for JSON parsing
    - [ ] Implement `!CALLHTTP` wrapper for outbound API calls
    - [x] Core ingest programs (`INGEST.*`) and LLM relay routines created
    - [ ] Create `IDX_UPDATE` subroutine to keep secondary indexes fresh
  - [ ] **Data Model & Indexing:**
    - [ ] Define dictionary layouts for each entity (key, attributes)
    - [ ] Create secondary index files (`IDX_TITLE`, `IDX_DATE`)
  - [ ] **Backup & Replication:**
    - [ ] Nightly export of QM files to QMBck format
    - [ ] Script to rsync dumps to ZFS pool `archive`
  - [ ] **Monitoring:**
    - [ ] Build `qm_health.py` to query `MEMORY` and `QMSTATUS`
    - [ ] Send alerts via Telegram if file load > 80% or errors logged

- [ ] **ZFS & Backup Automation (md12/md18/md3 pools):**
  - [ ] `auto_create_zfs_pools.sh`:
    - [ ] Detect disks, build `zpool create` commands (mirrors, RAID-Z2)
    - [ ] Idempotent: skip if pool exists
    - [ ] Store topology JSON report in `/reports/zfs_topology.json`
  - [ ] Snapshot scheduler:
    - [ ] Hourly, daily, weekly policies via cron or `zfs-auto-snap`
    - [ ] Retention pruning script
  - [ ] Scrub automation:
    - [ ] Weekly scrub cron job
    - [ ] Parse `zpool status` and log duration/errors
  - [ ] Telegram alerts:
    - [ ] Create `telegram_notify.py` utility
    - [ ] Hook into snapshot / scrub / SMART results
    - [ ] Severity levels & throttling
  - [ ] Log viewer web UI (Flask):
    - [ ] Serve rotating logs in `/logs/*`
    - [ ] Basic auth & search filter
- [ ] **AI Execution Engine (Phase-1 minimal):**
  - [ ] Feedback loop skeleton (`ai_engine.py`):
    - [ ] Plan->Execute->Check cycle framework
    - [ ] Plug-in interface for tasks
  - [ ] Secure script runner:
    - [ ] Sandbox via `subprocess` with allow-list
    - [ ] Capture stdout/stderr & exit code to JSON
  - [ ] Result parser library:
    - [ ] Regex / JSON parse helpers
    - [ ] Error classification
  - [ ] Self-correction guard:
    - [ ] Track retries per task in SQLite
    - [ ] Abort & alert after N failures
- [ ] **Thinking Window (Phase-1 console):**
  - [ ] CLI console: live task list + status spinner
  - [ ] JSON status emitter endpoint (`http://localhost:5000/think.json`) via Flask
- [x] **Project Setup:**
  - [x] Initialize Git repository for all scripts and documentation.
  - [x] Commit all initial tools and configurations.

### In Progress

- Developing server-side QM BASIC routines & deploy automation – **in progress**

### Done

- File ingesters implemented (`file_ingester.py`)
- File crawler and deduplicator implemented (`file_crawler.py`, `file_deduplicator.py`)
- Git repository initialized and initial commit created

---

## Phase 2: Indexing + Conversion (Aug 2025 - Sept 2025)

> Goal: searchable, tagged knowledge base with STT/TTS.

### To Do
- [ ] **Obsidian Sync:**
  - [ ] Script to mirror QM JSON records into Markdown files
  - [ ] Generate wiki-links and tag front-matter
- [ ] **Smart Transcribe App:**
  - [ ] Flask UI upload endpoint
  - [ ] Whisper batch backend + progress bar
  - [ ] Store transcripts in QM (entity `transcripts`)
- [ ] **Search Interface:**
  - [ ] Full-text search over QM via `LIKE` or external index (Meilisearch)
  - [ ] CLI and web endpoints
- [ ] **TTS Pipeline:**
  - [ ] ElevenLabs API wrapper
  - [ ] Job queue & MP3 storage strategy

---

## Phase 3: Autonomous Agents (Sept 2025 - Oct 2025)

> Goal: agents that run triggerable jobs and self-correct.

### To Do
- [ ] **Agent Scheduler:** cron-style JSON schedule parsed by AI engine
- [ ] **OpenQM Integration:** `JPARSE` and `!CALLHTTP` routines finished
- [ ] **Failure Analysis:** collect stack traces, GPT root-cause prompt
- [ ] **Auto-Patch Prototype:** generate patch diff, run unit tests, stage git commit

---

## Phase 4: Long-Term Infra (Oct 2025 - Nov 2025)

> Goal: archival durability and publishing.

### To Do
- [ ] **Cold Storage Pools:** script to migrate aged data to `archive` pool
- [ ] **Versioning Engine:** immutable object store; retrieve by date/hash
- [ ] **Publishing Pipeline:** static site generator for selected vault notes
- [ ] **Audit & Compliance:** tamper-evident logs, quarterly restore drill
