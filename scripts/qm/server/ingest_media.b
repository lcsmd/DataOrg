* PROGRAM: INGEST.MEDIA
* Purpose: Store MEDIA record with minimal params (filename, path, type, width, height, tags)
* Usage: CALL INGEST.MEDIA(jsonPayload)
$INCLUDE QM,med_equates.h

SUBROUTINE INGEST.MEDIA(jsonPayload)
    EQU FILE.NAME TO "MEDIA"
    OPEN FILE.NAME TO fMed ELSE ABORT "Cannot open MEDIA"
    JPARSE jsonPayload TO json
    OPEN "CONFIG" TO fCfg ELSE CREATE.FILE "CONFIG"; OPEN "CONFIG" TO fCfg
    READU nextId FROM fCfg, "MED.NEXTID" ELSE nextId=1
    id=nextId
    nextId+=1
    WRITE nextId ON fCfg, "MED.NEXTID"; WRITEU nextId ON fCfg, "MED.NEXTID"
    rec = ""
    rec<MED_FILENAME>=json<"filename">
    rec<MED_PATH>=json<"path">
    rec<MED_TYPE>=json<"type">
    rec<MED_CREATED>=OCONV(DATE(),"D4-"):" ":OCONV(TIME(),"MTS")
    rec<MED_TAGS>=json<"tags">
    rec<MED_WIDTH>=json<"width">
    rec<MED_HEIGHT>=json<"height">
    WRITE rec ON fMed, id ELSE CRT "Write failed"; RETURN 0
    RETURN id
END
