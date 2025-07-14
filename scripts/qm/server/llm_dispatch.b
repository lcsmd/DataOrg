* PROGRAM: LLM.DISPATCH
* Args: id (request id), reqRec (dynamic array), fRes (file handle to LLM_RESPONSE)
$INCLUDE QM,llr_equates.h
$INSERT CALLHTTP
SUBROUTINE LLM.DISPATCH(id, reqRec, fRes)
    engine = reqRec<2> ;* LLQ_ENGINE
    model  = reqRec<3>
    prompt = reqRec<4>
    params = reqRec<5>
    if engine = "auto" then
        * simple rule: prefer local first
        engine = "ollama"
    end

    select case engine
        case "ollama"
            url = "http://localhost:11434/api/generate"
            body = "{\"model\":\"" : model : "\",\"prompt\":\"" : prompt : "\"}"
            CALL CALLHTTP("POST", url, body, headers, 30, resp, status)
        case "openai"
            url = "https://api.openai.com/v1/chat/completions"
            headers = "Authorization: Bearer " : osread("OPENAI_KEY")
            body = "{\"model\":\"" : model : "\",\"messages\":[{\"role\":\"user\",\"content\":\"" : prompt : "\"}]}"
            CALL CALLHTTP("POST", url, body, headers, 30, resp, status)
        case default
            resp = "{\"error\":\"unknown engine\"}"
            status = 400
    end

    ts = OCONV(DATE(),"D4-") : " " : OCONV(TIME(),"MTS")
    resRec = ""
    resRec<1> = id           ;* LLR_REQ_ID
    resRec<2> = ts           ;* LLR_TS_DONE
    resRec<3> = resp         ;* LLR_RESPONSE_TEXT
    resRec<6> = status       ;* LLR_STATUS/CODE
    WRITE resRec ON fRes, id
END
