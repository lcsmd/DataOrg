# OpenQM Schema Design

This schema is optimised for the Unified Data Organisation project.  All files are given an integer **File ID** starting at 1, a singular **File Name**, and a three–letter **Prefix** used in:

* dictionary field IDs (e.g. `DOC.TITLE`)
* BASIC INCLUDE equates (`INCLUDE qm,doc_equates`)  
* program variable names

| File ID | File Name | Prefix | Purpose |
|--------:|-----------|--------|---------|
| 1 | `DOCUMENT` | `DOC` | Text documents, PDFs, office files |
| 2 | `MEDIA` | `MED` | Images, audio, video |
| 3 | `TRANSCRIPT` | `TRN` | Speech-to-text outputs |
| 4 | `TAG` | `TAG` | Tag definitions & hierarchies |
| 5 | `USER` | `USR` | People / accounts interacting with system |
| 6 | `JOB` | `JOB` | Batch jobs and AI tasks |
| 7 | `EVENT` | `EVT` | System / audit events |
| 8 | `CONFIG` | `CFG` | Key-value configuration settings |

---
## Field Layouts (attribute numbers)

### 1 DOCUMENT (DOC)
| # | EQUATE | Type | Notes |
|--:|--------|------|-------|
| 0 | `DOC.ID` | @ID | Numeric string (auto) |
| 1 | `DOC.TITLE` | String | |
| 2 | `DOC.PATH` | String | Full path or URI |
| 3 | `DOC.CHECKSUM` | String | SHA-256 |
| 4 | `DOC.CREATED` | Date | ISO-8601 |
| 5 | `DOC.TAGS` | MV list | Tag IDs |
| 6 | `DOC.MIME` | String | MIME type |

### 2 MEDIA (MED)
| # | EQUATE | Type | Notes |
|--:|--------|------|-------|
| 0 | `MED.ID` | @ID |
| 1 | `MED.FILENAME` | String |
| 2 | `MED.PATH` | String |
| 3 | `MED.TYPE` | String | image/audio/video |
| 4 | `MED.CREATED` | Date |
| 5 | `MED.TAGS` | MV |
| 6 | `MED.WIDTH` | Int |
| 7 | `MED.HEIGHT` | Int |

### 3 TRANSCRIPT (TRN)
| # | EQUATE | Type | Notes |
|--:|--------|------|-------|
| 0 | `TRN.ID` | @ID |
| 1 | `TRN.SOURCE_ID` | String | relates to MED or DOC |
| 2 | `TRN.TEXT` | Text | |
| 3 | `TRN.LANG` | String | ISO 639-1 |
| 4 | `TRN.CREATED` | Date |

### 4 TAG (TAG)
| # | EQUATE | Type | Notes |
|--:|--------|------|-------|
| 0 | `TAG.ID` | @ID |
| 1 | `TAG.NAME` | String |
| 2 | `TAG.PARENT` | String | Parent tag ID |
| 3 | `TAG.USE_COUNT` | Int | Updated on usage |

*(User, Job, Event, Config follow similar structure – see `setup_qm_schema.py` meta dict)*

---
## Dynamic Importance
The **schema.json** file maintained by `qm_schema.py` records `usage` per file and recomputes an `importance` score (EMA).  Business logic can promote heavily-used files/fields.

---
## Naming Rules
* Always singular file names (`DOCUMENT`, not `DOCUMENTS`).
* Three-letter uppercase prefix used for:  
  * Dictionary equates  
  * BASIC variable prefixes  
  * Include filenames: `doc_equates.h`
* Attribute 0 is always the record ID (stored as string).

---
## Creation Routines
`scripts/qm/setup_qm_schema.py` will:
1. Create each QM file if missing.
2. Create DICT entries for every field (`EQUATE` type).
3. Write INCLUDE files with EQU statements to `scripts/qm/include/`.

Run:
```bash
python3 scripts/qm/setup_qm_schema.py --create-files --write-includes
```

The script uses `qm_connection` to send commands and updates `schema.json` automatically.
