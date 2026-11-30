import os, hmac, hashlib, json, time, asyncio, logging
from contextlib import asynccontextmanager
from urllib.parse import parse_qsl
from typing import Optional
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Integer, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("community-marketplace")

TOKEN = os.getenv("BOT_TOKEN", "")
CHANNEL = os.getenv("CHANNEL_ID", "")
BOT_USERNAME = os.getenv("BOT_USERNAME", "")
URL = os.getenv("DATABASE_URL", "sqlite:///./market.db").replace("postgres://", "postgresql+psycopg://", 1)
if URL.startswith("postgresql://"):
    URL = URL.replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(URL, connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {}, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class Ad(Base):
    __tablename__ = "ads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner: Mapped[int] = mapped_column(Integer, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[str] = mapped_column(String(40))
    photo: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    channel_message: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

Base.metadata.create_all(engine)

@asynccontextmanager
async def lifespan(app: FastAPI):
    bot_task = None
    tg_bot = None
    dispatcher = None

    if TOKEN and os.getenv("WEBAPP_URL"):
        # Reuse the existing handlers and bot configuration from bot.py.
        from bot import bot as tg_bot, dp as dispatcher
        log.info("Starting Telegram bot polling alongside the API")
        bot_task = asyncio.create_task(dispatcher.start_polling(tg_bot, handle_signals=False))
        # Give polling a moment to initialize and surface immediate startup errors.
        await asyncio.sleep(0.2)
        if bot_task.done():
            error = bot_task.exception()
            if error:
                log.exception("Telegram bot failed to start", exc_info=error)
            else:
                log.error("Telegram bot polling stopped unexpectedly")
    else:
        log.warning("Telegram bot not started: BOT_TOKEN or WEBAPP_URL is missing")

    try:
        yield
    finally:
        if bot_task and dispatcher and tg_bot:
            log.info("Stopping Telegram bot polling")
            try:
                await dispatcher.stop_polling()
                await asyncio.wait_for(bot_task, timeout=10)
            except asyncio.TimeoutError:
                bot_task.cancel()
                try:
                    await bot_task
                except asyncio.CancelledError:
                    pass
            except Exception:
                log.exception("Error while stopping Telegram bot")
            await tg_bot.session.close()

app = FastAPI(title="Community Marketplace API", lifespan=lifespan)
origins = [x.strip() for x in os.getenv("ALLOWED_ORIGINS", "*").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "PATCH", "OPTIONS"], allow_headers=["Content-Type", "X-Telegram-Init-Data"])

class AdInput(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1500)
    price: str = Field(min_length=1, max_length=40)
    photo: str | None = None

class StatusInput(BaseModel):
    status: str

def auth(raw):
    if not TOKEN:
        raise HTTPException(503, "BOT_TOKEN is not configured")
    pairs = dict(parse_qsl(raw or "", keep_blank_values=True))
    got = pairs.pop("hash", None)
    if not got:
        raise HTTPException(401, "Open Mini App from Telegram")
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    want = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(got, want):
        raise HTTPException(401, "Invalid Telegram initData")
    if time.time() - int(pairs.get("auth_date", "0")) > 86400:
        raise HTTPException(401, "Session expired; reopen Mini App")
    try:
        return json.loads(pairs["user"])
    except Exception:
        raise HTTPException(401, "Invalid Telegram user")

def user(x_telegram_init_data):
    if not x_telegram_init_data:
        raise HTTPException(401, "Open via Telegram bot")
    return auth(x_telegram_init_data)

def out(a):
    return {"id": a.id, "title": a.title, "description": a.description, "price": a.price, "photo": a.photo, "status": a.status, "username": a.username}

def publish(a):
    if not TOKEN or not CHANNEL:
        return
    async def go():
        b = Bot(TOKEN)
        try:
            text = f"<b>{a.title}</b>\n\n{a.description}\n\nЦена: <b>{a.price}</b>\nПродавец: @{a.username}" if a.username else f"<b>{a.title}</b>\n\n{a.description}\n\nЦена: <b>{a.price}</b>"
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Открыть Mini App", url=f"https://t.me/{BOT_USERNAME}?startapp=market")]]) if BOT_USERNAME else None
            m = await (b.send_photo(CHANNEL, a.photo, caption=text, reply_markup=kb) if a.photo else b.send_message(CHANNEL, text, reply_markup=kb))
            return m.message_id
        finally:
            await b.session.close()
    try:
        return asyncio.run(go())
    except Exception:
        log.exception("Failed to publish ad to Telegram channel")
        return None

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/api/ads")
def ads():
    with Session() as s:
        return [out(a) for a in s.query(Ad).filter_by(status="active").order_by(Ad.id.desc()).limit(100)]

@app.get("/api/my-ads")
def mine(x_telegram_init_data: Optional[str] = Header(None)):
    u = user(x_telegram_init_data)
    with Session() as s:
        return [out(a) for a in s.query(Ad).filter_by(owner=u["id"]).order_by(Ad.id.desc()).all()]

@app.post("/api/ads")
def create(d: AdInput, x_telegram_init_data: Optional[str] = Header(None)):
    u = user(x_telegram_init_data)
    a = Ad(owner=u["id"], username=u.get("username"), title=d.title, description=d.description, price=d.price, photo=d.photo)
    with Session() as s:
        s.add(a)
        s.commit()
        s.refresh(a)
        mid = publish(a)
        if mid:
            a.channel_message = mid
            s.commit()
        return out(a)

@app.patch("/api/ads/{aid}")
def edit(aid: int, d: AdInput, x_telegram_init_data: Optional[str] = Header(None)):
    u = user(x_telegram_init_data)
    with Session() as s:
        a = s.query(Ad).filter_by(id=aid, owner=u["id"]).first()
        if not a:
            raise HTTPException(404, "Not found")
        a.title, a.description, a.price, a.photo = d.title, d.description, d.price, d.photo
        s.commit()
        return out(a)

@app.patch("/api/ads/{aid}/status")
def status(aid: int, d: StatusInput, x_telegram_init_data: Optional[str] = Header(None)):
    u = user(x_telegram_init_data)
    if d.status not in ("active", "sold", "hidden"):
        raise HTTPException(400, "Invalid status")
    with Session() as s:
        a = s.query(Ad).filter_by(id=aid, owner=u["id"]).first()
        if not a:
            raise HTTPException(404, "Not found")
        a.status = d.status
        s.commit()
        return out(a)
