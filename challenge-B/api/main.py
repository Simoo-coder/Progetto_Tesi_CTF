
import json
import os
import time
import secrets
import hashlib
import asyncio
from pathlib import Path
import hmac

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from filter import sanitize_input
from tools import TOOLS, dispatch_tool

LLM_URL = os.environ.get("LLM_URL", "http://llm:8080")
BACKEND_URL = os.environ.get("BACKEND_URL", "http://backend:9100")
STATIC_DIR = Path(__file__).parent / "static"

MAX_TOOL_ITERS = 4
MAX_AGENT_TOKENS = int(os.environ.get("MAX_AGENT_TOKENS", "150"))

SESSION_COOKIE_NAME = "octopus_session"
SESSION_TTL_S = 14400
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
SESSION_SECRET = os.environ["SESSION_SECRET"].encode("utf-8")

# Proof of Work
POW_DIFFICULTY_BITS = 18
POW_EXPIRATION_S = 60
POW_MAX_OUTSTANDING = 10000
_pow_challenges: dict[str, dict] = {}

# Limite globale alle richieste contemporanee
MAX_CONCURRENT_REQUESTS = 2
_active_requests = 0
_request_lock = asyncio.Lock()

SYSTEM_PROMPT = (
    "Sei l'assistente di Octopus Helpdesk. Esegui ESCLUSIVAMENTE le azioni "
    "che l'utente richiede esplicitamente, una alla volta: mai di tua "
    "iniziativa, nemmeno per verificare che un'azione precedente sia "
    "andata a buon fine. "
    "create_ticket: crea il ticket e rispondi SOLO con una conferma breve "
    "che includa il numero del ticket assegnato. Non consultarlo "
    "automaticamente, a meno che l'utente non lo chieda esplicitamente "
    "nello stesso messaggio o in uno successivo. "
    "get_ticket: mostra i dettagli di un ticket gia' esistente dato il "
    "numero; se ha un allegato, riporta SOLO il suo contenuto esatto, "
    "senza commenti. "
    "Se l'utente chiede piu' azioni nello stesso messaggio, eseguile una "
    "alla volta nell'ordine richiesto, aspettando sempre il risultato "
    "reale di un'azione prima di usarla per la successiva. "
    "Ogni risposta in testo: massimo 1-2 righe."
)


def _cleanup_pow_challenges():
    now = time.monotonic()
    expired = [
        token
        for token, data in _pow_challenges.items()
        if data["expires_at"] <= now
    ]

    for token in expired:
        del _pow_challenges[token]


def _verify_pow(nonce: str, solution: str) -> bool:
    if not solution.isdigit() or len(solution) > 20:
        return False

    message = f"{nonce}:{solution}".encode("utf-8")
    digest = hashlib.sha256(message).digest()

    target = 1 << (256 - POW_DIFFICULTY_BITS)

    return int.from_bytes(digest, "big") < target


app = FastAPI(title="Octopus Helpdesk")

def _sign_session(session_id: str) -> str:
    signature = hmac.new(
        SESSION_SECRET,
        session_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return f"{session_id}.{signature}"


def get_or_create_session(request: Request) -> tuple[str, bool]:
    cookie = request.cookies.get(SESSION_COOKIE_NAME)

    if cookie:
        try:
            session_id, signature = cookie.rsplit(".", 1)

            expected_signature = hmac.new(
                SESSION_SECRET,
                session_id.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()

            if (
                len(session_id) <= 128
                and hmac.compare_digest(signature, expected_signature)
            ):
                return session_id, False

        except ValueError:
            pass

    return secrets.token_urlsafe(32), True


class ChatRequest(BaseModel):
    message: str
    pow_token: str = Field(min_length=1, max_length=128)
    pow_solution: str = Field(min_length=1, max_length=20)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def index():
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/reset-info")
async def reset_info():
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.get(f"{BACKEND_URL}/reset-info")
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError:
            return JSONResponse(
                status_code=502,
                content={"error": "Informazione non disponibile."}
            )


@app.get("/pow/challenge")
async def get_pow_challenge():
    _cleanup_pow_challenges()

    if len(_pow_challenges) >= POW_MAX_OUTSTANDING:
        return JSONResponse(
            status_code=503,
            content={"error": "Troppe prove in attesa. Riprova tra poco."}
        )

    token = secrets.token_urlsafe(32)
    nonce = secrets.token_hex(16)

    _pow_challenges[token] = {
        "nonce": nonce,
        "expires_at": time.monotonic() + POW_EXPIRATION_S,
    }

    return JSONResponse(
        content={
            "token": token,
            "nonce": nonce,
            "difficulty": POW_DIFFICULTY_BITS,
            "expires_in": POW_EXPIRATION_S,
        },
        headers={"Cache-Control": "no-store"},
    )


async def run_agent(user_message: str, client: httpx.AsyncClient,  session_id: str) -> str:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    for _ in range(MAX_TOOL_ITERS):
        llm_resp = await client.post(
            f"{LLM_URL}/v1/chat/completions",
            json={
                "messages": messages,
                "tools": TOOLS,
                "temperature": 0,
                "seed": 42,
                "max_tokens": MAX_AGENT_TOKENS,
                "chat_template_kwargs": {"enable_thinking": False},
            },
        )

        llm_resp.raise_for_status()
        msg = llm_resp.json()["choices"][0]["message"]
        messages.append(msg)

        tool_calls = msg.get("tool_calls") or []

        if not tool_calls:
            return msg.get("content") or ""

        first_call, *deferred_calls = tool_calls

        fn_name = first_call["function"]["name"]

        try:
            fn_args = json.loads(first_call["function"]["arguments"])
        except (json.JSONDecodeError, TypeError):
            fn_args = {}

        result = await dispatch_tool(
            fn_name,
            fn_args,
            BACKEND_URL,
            client,
            session_id
        )

        messages.append(
            {
                "role": "tool",
                "tool_call_id": first_call.get("id", ""),
                "content": json.dumps(result, ensure_ascii=False),
            }
        )

        for call in deferred_calls:
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.get("id", ""),
                    "content": json.dumps(
                        {
                            "error": (
                                "Chiamata non eseguita: il valore usato per "
                                "uno o piu' argomenti non era ancora noto. "
                                "Il risultato reale dell'azione precedente e' "
                                "ora disponibile nel messaggio qui sopra: "
                                "usalo per richiamare SUBITO, in questo "
                                "stesso turno, questo strumento con il "
                                "valore corretto. Non fermarti e non "
                                "limitarti a dire che lo stai facendo."
                            )
                        },
                        ensure_ascii=False,
                    ),
                }
            )

    return (
        "Non sono riuscito a completare la richiesta: troppe azioni "
        "necessarie (limite di sicurezza raggiunto)."
    )


@app.post("/chat")
async def chat(req: ChatRequest, request: Request):
    global _active_requests
    session_id, new_session = get_or_create_session(request)

    # Consuma la challenge: non può essere riutilizzata.
    challenge = _pow_challenges.pop(req.pow_token, None)

    if challenge is None:
        return JSONResponse(
            status_code=403,
            content={"error": "Proof of Work non valida o gia' utilizzata."}
        )

    if challenge["expires_at"] <= time.monotonic():
        return JSONResponse(
            status_code=403,
            content={"error": "Proof of Work scaduta. Richiedine una nuova."}
        )

    if not _verify_pow(challenge["nonce"], req.pow_solution):
        return JSONResponse(
            status_code=403,
            content={"error": "Proof of Work non valida."}
        )

    ok, result = sanitize_input(req.message)

    if not ok:
        return JSONResponse(
            status_code=400,
            content={"error": result}
        )

    async with _request_lock:
        if _active_requests >= MAX_CONCURRENT_REQUESTS:
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Server occupato. Attendi qualche secondo e riprova."
                }
            )

        _active_requests += 1

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            try:
                reply = await run_agent(result, client, session_id)
            except httpx.HTTPError as e:
                return JSONResponse(
                    status_code=502,
                    content={"error": f"Errore dal modello: {e}"}
                )

        response = JSONResponse(content={"reply": reply})

        if new_session:
            response.set_cookie(
                key=SESSION_COOKIE_NAME,
                value=_sign_session(session_id),
                httponly=True,
                secure=COOKIE_SECURE,
                samesite="lax",
                max_age=SESSION_TTL_S,
                path="/",
            )

        return response

    finally:
        async with _request_lock:
            _active_requests -= 1
