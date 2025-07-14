* PROGRAM: INGEST.TRANSCRIPT
* Purpose: Store TRANSCRIPT record
* Usage: CALL INGEST.TRANSCRIPT(jsonPayload)
$INCLUDE QM,trn_equates.h
$INSERT JPARSE
SUBROUTINE INGEST.TRANSCRIPT(jsonPayload)
    EQU FILE.NAME TO "TRANSCRIPT"
    OPEN FILE.NAME TO fTrn ELSE ABORT "Cannot open TRANSCRIPT"
    CALL JPARSE(jsonPayload, json)
    OPEN "CONFIG" TO fCfg ELSE CREATE.FILE "CONFIG"; OPEN "CONFIG" TO fCfg
    READU nextId FROM fCfg, "TRN.NEXTID" ELSE nextId=1
    id = nextId ; nextId+=1
    WRITE nextId ON fCfg, "TRN.NEXTID"; WRITEU nextId ON fCfg, "TRN.NEXTID"
    rec=""
    rec<TRN_SOURCE_ID>=json<"source_id">
    rec<TRN_TEXT>=json<"text">
    rec<TRN_LANG>=json<"lang">
    rec<TRN_CREATED>=OCONV(DATE(),"D4-"):" ":OCONV(TIME(),"MTS")
    WRITE rec ON fTrn, id ELSE CRT "Write failed"; RETURN 0
    RETURN id
END
