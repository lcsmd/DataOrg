# 🧭 **Project Management Document (PMD)**

**Project Name:** Unified Data Organization and Automation Framework
**Project Owner:** Dr. Lawrence C. Sullivan
**Version:** 1.0
**Last Updated:** July 13, 2025

---

## 🔖 **1. Executive Summary**

The *Data Organization* project seeks to unify and structure all personal, professional, academic, legal, clinical, and technical data into a comprehensive and queryable system. It introduces automation, AI augmentation, and transparency to data ingestion, indexing, backup, and retrieval. The project employs tiered development—starting with critical foundational tools (Tier 1), then adding intelligent indexing, autonomous agents, and eventually long-term archival structures.

The system must support autonomous operation (self-correcting scripts, AI logic loop), allow complete user visibility (through a “thinking window”), and remain resilient to complexity drift or silent failures.

---

## 🧱 **2. Project Scope**

### 2.1 In-Scope:

* Multi-source ingestion (email, voice, video, docs, iCloud, NAS, VMs)
* ZFS-based storage and scrub/alert routines
* Whisper + TTS (e.g., ElevenLabs) transcription/voice pipelines
* OpenQM and Obsidian integration
* AI agent capable of code execution, monitoring, and auto-correction
* Automated backups, deduplication, version tracking
* Infrastructure monitoring with Telegram alerting
* “Thinking window” to expose live AI behavior

### 2.2 Out of Scope (Current Phases):

* Public interfaces or portals
* Real-time collaborative editing
* Mobile UI apps (though future iPhone AI assistant is in parallel scope)
* Machine-learning model training (inference use only)

---

## 📅 **3. Project Timeline**

| Phase                          | Start     | End       | Milestones                                                         |
| ------------------------------ | --------- | --------- | ------------------------------------------------------------------ |
| Phase 1: Foundations           | July 2025 | Aug 2025  | File intake, ZFS automation, Telegram alerts, Feedback loop engine |
| Phase 2: Indexing + Conversion | Aug 2025  | Sept 2025 | Obsidian sync, Smart Transcribe, search interface, audio response  |
| Phase 3: Autonomous Agents     | Sept 2025 | Oct 2025  | GPT/OpenQM agents, triggerable jobs, correction analysis           |
| Phase 4: Long-Term Infra       | Oct 2025  | Nov 2025  | Cold archival pools, versioning, long-term publishing engine       |

---

## 🎯 **4. Project Objectives and Deliverables**

| Objective                 | Description                                       | Deliverables                             |
| ------------------------- | ------------------------------------------------- | ---------------------------------------- |
| 🧩 Data Consolidation     | Aggregate across platforms and clouds             | File ingestors, crawler, mount logic     |
| 🔍 Index & Tag            | Tagging, date/time parsing, person/entity mapping | OpenQM-linked tag DB, auto-tag functions |
| 🎙️ Transcription & Audio | Transcribe and convert content (TTS & STT)        | Smart Transcribe web app, MP3 generator  |
| 🤖 AI Execution Engine    | Feedback loop for GPT+code+terminal               | Script runner, result parser, corrector  |
| 🧠 Thinking Window        | Show AI's active goals, thoughts, tasks           | Web UI console, exposed logs             |
| 💾 Archival & Backup      | Snapshots, sync, cloud mirror, cold storage       | ZFS pools, Telegram alerts, log viewer   |

---

## 🔧 **5. Technical Architecture**

### 5.1 Hardware

* Dell R7525 (Proxmox GPU node)
* Dell R740 (Proxmox support node)
* Dell MD1200 + PCIe SSDs for `md12`, `md18`, and `md3` pools
* Synology RS2416+ (Btrfs) for legacy access
* Mac Pro, MacBook Pro, Surface Studio/Pro (for intake)

### 5.2 Software Stack

* Proxmox VE, Ubuntu Server, ZFS
* Python (scripts, automation, Flask apps)
* OpenQM multivalue database
* Whisper + ElevenLabs (TTS)
* Obsidian (note vaults)
* Ansible (deployment), rsync, Git

### 5.3 Network and Access

* VLAN-separated trusted network (10.1.x.x)
* HAProxy reverse proxy (`*.lcs.ai`)
* Remote access via Tailscale + SSH + VPN
* Telegram Bot alerting (ID: `7666638509`)

---

## 🧠 **6. Intelligent Agent Features (Tier 3)**

* Autonomous script runner (`auto_create_zfs_pools.sh`, ingestors, taggers)
* Loop detection for failed fix-attempt patterns
* JSON status emitter for “thinking window”
* GPT + OpenQM interaction routines (`JPARSE`, `!CALLHTTP`)
* Guardrails: self-halt, self-notify on condition met (e.g., repeated exceptions)

---

## 🔐 **7. Security & Privacy Plan**

* AES-256 full-disk encryption (ZFS-native where needed)
* Access control via SSH keys + VPN + ACLs
* Secrets stored in Bitwarden, synced and AI-accessible read-only
* No unencrypted cloud storage
* System audits with tamper detection for archive pools

---

## 🧪 **8. Quality Assurance Plan**

| Area         | QA Strategy                                                    |
| ------------ | -------------------------------------------------------------- |
| Scripts      | All run in dry-run mode first; logged; sandbox mode available  |
| AI Loops     | Guard logic tracks number of self-correct attempts per pattern |
| Backups      | Weekly snapshot validation, hash checks                        |
| Transcripts  | Sample verification by manual and LLM-aided methods            |
| Tags/Indexes | Random sampling + tag consistency report generator             |
| Alerts       | Telegram failures flagged with severity level                  |

---

## 📊 **9. Monitoring & Reporting**

* Telegram health checks: ZFS status, disk SMART, errors
* Nightly AI log rollup (Markdown)
* “Thinking window” (console + JSON emitter) shows live plan, logic state
* Weekly summary: changes made, tasks triggered, errors resolved

---

## ⚠️ **10. Risk Register**

| Risk                     | Likelihood | Impact | Response                              |
| ------------------------ | ---------- | ------ | ------------------------------------- |
| Silent corruption (ZFS)  | Low        | High   | Frequent snapshots, scrubs, Telegram  |
| AI self-correction loop  | Medium     | Medium | Max attempts, force-halt, user alert  |
| Device failure (JBOD)    | High       | High   | RAIDZ2 + cold backup + alerting       |
| NAS failure (Btrfs)      | High       | Low    | Archive to ZFS, audit logs            |
| Overload from tier creep | Medium     | High   | Scope locks per tier with freeze gate |

---

## 👥 **11. Stakeholders**

| Name                     | Role                 | Needs                                      |
| ------------------------ | -------------------- | ------------------------------------------ |
| Dr. Lawrence C. Sullivan | Architect, Operator  | Full control, AI collaboration, resilience |
| GPT Agent                | Tool and Co-Executor | Logic loop, debug tools, terminal feedback |
| Family/Future Users      | Beneficiaries        | Accessible, trustworthy archive            |
| Legal/Medical reviewers  | Auditors             | Transparent versioning, traceability       |

---

## 🔁 **12. Change Management**

* Changes to tier structure must go through a scoped review
* Critical failures trigger temporary freeze and “Shift up” protocol
* Each script/component must log version and runtime config for traceability

---

## 📂 **13. Documentation Strategy**

All files tracked under Git. Key documents include:

* `pmd.md` – This PMD
* `charter.md` – Project charter
* `tier_roadmap.md` – All tiers and gates
* `tools_and_scripts.md` – All automation tools, by function
* `logbook/YYYY-MM-DD.md` – Daily activity, error resolutions, notes

---

## 📘 **14. Deliverable Repositories**

| Name                 | Path or Domain           | Purpose                             |
| -------------------- | ------------------------ | ----------------------------------- |
| Obsidian Vault       | `/vault/`                | Index, tags, notes, links           |
| OpenQM DB            | `10.1.34.103`            | Tagged metadata, transcript storage |
| Transcribe UI        | `https://speech.lcs.ai`  | File intake, STT/TTS                |
| AI “Thinking” Window | `http://ubu2:XXXX/think` | Active status                       |
| Git Repos            | `/opt/org/git/`          | Scripts, agents, dashboards         |

---

## ✅ **15. Completion Criteria (Tier 1)**

* Working file crawler + deduper
* Telegram ZFS alerting + health checks
* GPT auto-runner + result monitor
* Self-correct loop enabled, with max guard
* “Thinking window” console output working
* Git commit of all active tools and configs

---

