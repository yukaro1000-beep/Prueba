import os
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.ext import Application, CommandHandler, ContextTypes

from cookie_engine import CookieEngine

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(exist_ok=True)

app = FastAPI(title="Nexus Cookie Checker")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

engine = CookieEngine()
telegram_app: Optional[Application] = None


class CheckRequest(BaseModel):
    cookies: List[str]
    target_url: Optional[str] = None


@app.get("/")
async def serve_webapp():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return JSONResponse(
            status_code=200,
            content={"status": "ok", "message": "Nexus Cookie Checker activo (falta static/index.html)"},
        )
    return FileResponse(str(index_file))


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.post("/api/check")
async def api_check(payload: CheckRequest):
    if not payload.cookies:
        raise HTTPException(status_code=400, detail="Debes enviar al menos una cookie.")
    try:
        results = await engine.check_batch(
            cookies=payload.cookies,
            target_url=payload.target_url,
        )
        return {
            "total": len(results),
            "results": [r.__dict__ for r in results],
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    webapp_url = os.getenv("WEBAPP_URL", "").strip()
    if not webapp_url:
        await update.message.reply_text(
            "Nexus Cookie Checker listo. Configura WEBAPP_URL en Render para abrir el panel."
        )
        return

    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("Abrir Nexus Cookie Checker", web_app=WebAppInfo(url=webapp_url))]]
    )
    await update.message.reply_text("Toca el botón para abrir la WebApp:", reply_markup=keyboard)


@app.on_event("startup")
async def on_startup() -> None:
    global telegram_app
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        return

    telegram_app = Application.builder().token(token).build()
    telegram_app.add_handler(CommandHandler("start", start_command))
    await telegram_app.initialize()
    await telegram_app.start()
    if telegram_app.updater:
        await telegram_app.updater.start_polling()


@app.on_event("shutdown")
async def on_shutdown() -> None:
    global telegram_app
    if telegram_app is not None:
        if telegram_app.updater:
            await telegram_app.updater.stop()
        await telegram_app.stop()
        await telegram_app.shutdown()
        telegram_app = None
