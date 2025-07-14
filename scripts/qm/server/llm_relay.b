* PROGRAM: LLM.RELAY
* Purpose: Single entry point for all LLM calls. Receives JSON payload, logs request, dispatches to engine, stores response.
* Usage: CALL LLM.RELAY(jsonPayload) returning llmResponse
*
* Payload example:
*   {
*     "engine":"auto",   ;* or "openai","ollama"
*     "model":"gpt-4o",
*     "prompt":"Translate ...",
*     "params": {"temperature":0.7}
*   }
*
$INCLUDE QM,llq_equates.h   ;* LLM_REQUEST equates
$INCLUDE QM,llr_equates.h   ;* LLM_RESPONSE equates
$INSERT JPARSE
$INSERT CALLHTTP           ;* wrapper that returns response body

SUBROUTINE LLM.RELAY(jsonPayload)

    * Parse JSON
    CALL JPARSE(jsonPayload, json)

    engine  = json<"engine">
    model   = json<"model">
    prompt  = json<"prompt">
    params  = json<"params">

    IF engine = "" THEN engine = "auto"

    *--- open files ---
    OPEN "LLM_REQUEST" TO fReq ELSE CREATE.FILE "LLM_REQUEST"; OPEN "LLM_REQUEST" TO fReq
    OPEN "LLM_RESPONSE" TO fRes ELSE CREATE.FILE "LLM_RESPONSE"; OPEN "LLM_RESPONSE" TO fRes
    OPEN "CONFIG" TO fCfg ELSE CREATE.FILE "CONFIG"; OPEN "CONFIG" TO fCfg

    *--- allocate id ---
    READU nextId FROM fCfg, "LLQ.NEXTID" ELSE nextId = 1
    id = nextId ; nextId += 1
    WRITE nextId ON fCfg, "LLQ.NEXTID" ; WRITEU nextId ON fCfg, "LLQ.NEXTID"

    now = OCONV(DATE(),"D4-") : " " : OCONV(TIME(),"MTS")

    reqRec = ""
    reqRec<LLQ_ENGINE>    = engine
    reqRec<LLQ_MODEL>     = model
    reqRec<LLQ_PROMPT>    = prompt
    reqRec<LLQ_PARAMS>    = json<"params">
    reqRec<LLQ_TS_SUBMIT> = now
    reqRec<LLQ_STATUS>    = "queued"
    WRITE reqRec ON fReq, id

    *--- dispatch synchronously ---
    CALL LLM.DISPATCH(id, reqRec, fRes)

    READ respRec FROM fRes, id ELSE
        CRT "LLM response missing" ; RETURN ""
    END
    responseText = respRec<LLR_RESPONSE_TEXT>
    RETURN responseText
END
