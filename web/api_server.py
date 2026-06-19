"""
Gor Landing Page Chat API
Landing page widget'ı için web chat endpoint'i – marketing_agent ile aynı AI motoru.
"""

from __future__ import annotations

import datetime
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import Optional

# Proje kökünden marketing_agent importu
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel, Field

from marketing_agent import (
    build_telegram_deep_link,
    classify_intent,
    configure_client,
    generate_telegram_reply,
    get_landing_cta_links,
    parse_deep_link_payload,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
API_PORT = int(os.getenv("GOR_API_PORT", "8080"))
ALLOWED_ORIGINS = os.getenv(
    "LANDING_ALLOWED_ORIGINS",
    "*",
).split(",")

if OPENAI_API_KEY:
    configure_client(OpenAI(api_key=OPENAI_API_KEY))

app = FastAPI(title="Gor Landing Chat API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in ALLOWED_ORIGINS if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_sessions: dict[str, dict] = {}


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: Optional[str] = None
    user_name: str = "Guest"
    campaign: str = "roi_analysis"
    lang: str = "TR"


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    lead_score: int
    intent: str
    telegram_deep_link: str


def _evaluate_lead_score(text: str) -> int:
    score = 10
    keywords = {
        "e-commerce": 25, "wildberries": 20, "ozon": 20, "enterprise": 20, "b2b": 15,
        "logistic": 25, "automation": 15, "erp": 20, "million": 30, "milyon": 30, "ceo": 25,
    }
    lower = text.lower()
    for word, pts in keywords.items():
        if word in lower:
            score += pts
    return min(score, 100)


@app.get("/api/health")
def health():
    return {"status": "ok", "openai_configured": bool(OPENAI_API_KEY)}


@app.get("/api/links")
def get_links():
    """Landing page butonları için tüm deep link'ler."""
    return {
        "telegram_bot": build_telegram_deep_link("roi_analysis"),
        "campaigns": get_landing_cta_links(),
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    if not OPENAI_API_KEY:
        raise HTTPException(status_code=503, detail="OpenAI API yapılandırılmamış.")

    session_id = req.session_id or str(uuid.uuid4())
    session = _sessions.setdefault(session_id, {"history": [], "campaign": req.campaign})

    meta = parse_deep_link_payload(req.campaign)
    intent = classify_intent(req.message, explicit_intent=meta["intent"])
    lead_score = _evaluate_lead_score(req.message)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        reply = generate_telegram_reply(
            user_message=req.message,
            user_name=req.user_name,
            lead_score=lead_score,
            current_time=now,
            chat_history=session["history"],
            intent=intent,
            source=meta["source"],
        )
    except Exception as e:
        logger.exception("Chat API hatası: %s", e)
        raise HTTPException(status_code=502, detail="AI yanıtı üretilemedi.") from e

    session["history"].append({"role": "user", "content": req.message})
    session["history"].append({"role": "assistant", "content": reply})
    if len(session["history"]) > 16:
        session["history"] = session["history"][-16:]

    if lead_score >= 60:
        logger.info("KRİTİK LEAD (web): session=%s score=%s", session_id, lead_score)

    return ChatResponse(
        reply=reply,
        session_id=session_id,
        lead_score=lead_score,
        intent=intent,
        telegram_deep_link=build_telegram_deep_link(req.campaign),
    )


STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def main():
    import uvicorn
    uvicorn.run("api_server:app", host="0.0.0.0", port=API_PORT, reload=False)


if __name__ == "__main__":
    main()
