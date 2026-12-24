import os
import time
import sqlite3
import asyncio
import threading
from flask import Flask
import telebot
from telebot import types
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.functions.channels import (
    JoinChannelRequest,
    LeaveChannelRequest,
    GetFullChannelRequest,
)
from telethon.tl.functions.messages import (
    ImportChatInviteRequest,
    SendReactionRequest,
    GetMessagesViewsRequest,
    SendVoteRequest,
    GetFullChatRequest,
)
from telethon.tl.functions.phone import (
    JoinGroupCallRequest,
    EditGroupCallParticipantRequest,
)
from telethon.tl.types import (
    ReactionEmoji,
    InputGroupCall,
    DataJSON,
    PeerChannel,
)
from telethon.errors import (
    SessionPasswordNeededError,
    InviteRequestSentError,
    UserAlreadyParticipantError,
)

# ==========================================================
#   𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓  —  𝐂𝐎𝐍𝐅𝐈𝐆
# ==========================================================
BOT_TOKEN = "9058619857:AAFFduP6mz6vrQuWojHGIVPbDrdfqj_M3yo"

OWNER_1_USERNAME = "@VVIPSHIVAM0099"
OWNER_2_USERNAME = "@SULTANxBHAI"
OWNER_IDS = [8959877587, 8923985884]

API_ID = 32947209
API_HASH = "e2015a5e5bbdaa2845df967791da2d45"
DB_FILE = "m2m_bot.db"
START_TIME = time.time()

# ==========================================================
#   24/7 𝐊𝐄𝐄𝐏 𝐀𝐋𝐈𝐕𝐄 𝐒𝐄𝐑𝐕𝐄𝐑
# ==========================================================
app_web = Flask(__name__)

@app_web.route("/")
def home():
    return "𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓 𝐈𝐒 𝐎𝐍𝗟𝗜𝗡𝗘 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app_web.run(host="0.0.0.0", port=port, use_reloader=False)

threading.Thread(target=run_web, daemon=True).start()

# ==========================================================
#   𝐏𝐋𝐀𝐍𝐒 𝐂𝐎𝐍𝐅𝐈𝐆
# ==========================================================
PLANS = {
    "3h":  {"label": "⚡ 𝟑 𝐇𝐑𝐒 - 𝟑𝟗 𝐑𝐒",      "price": 39,  "seconds": 3 * 3600},
    "1d":  {"label": "🔥 𝟏 𝐃𝐀𝐘 - 𝟗𝟗 𝐑𝐒",      "price": 99,  "seconds": 1 * 86400},
    "10d": {"label": "💎 𝟏𝟎 𝐃𝐀𝐘𝐒 - 𝟑𝟗𝟗 𝐑𝐒",   "price": 399, "seconds": 10 * 86400},
    "30d": {"label": "👑 𝟑𝟎 𝐃𝐀𝐘𝐒 - 𝟕𝟗𝟗 𝐑𝐒",   "price": 799, "seconds": 30 * 86400},
}

# ==========================================================
#   𝐃𝐀𝐓𝐀𝐁𝐀𝐒𝐄 𝐒𝐄𝐓𝐔𝐏 (SQLite)
# ==========================================================
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        plan_key TEXT,
        expiry_ts REAL DEFAULT 0,
        expired_notified INTEGER DEFAULT 0,
        ids_added INTEGER DEFAULT 0,
        requests_sent INTEGER DEFAULT 0
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS daily_stats (
        day_key TEXT PRIMARY KEY,
        joins_votes INTEGER DEFAULT 0
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS sessions (
        phone TEXT PRIMARY KEY,
        session_str TEXT,
        added_by INTEGER,
        locked INTEGER DEFAULT 1
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS broadcasts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at REAL
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS broadcast_seen (
        broadcast_id INTEGER,
        user_id INTEGER,
        PRIMARY KEY (broadcast_id, user_id)
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        plan_key TEXT,
        utr TEXT,
        photo_file_id TEXT,
        status TEXT DEFAULT 'pending'
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS payment_keywords (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        keyword TEXT UNIQUE,
        plan_key TEXT,
        amount INTEGER
    )""")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", ("owner_1", OWNER_1_USERNAME))
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", ("owner_2", OWNER_2_USERNAME))
    c.execute("SELECT COUNT(*) FROM payment_keywords")
    if c.fetchone()[0] == 0:
        defaults = [
            ("39", "3h", 39),
            ("99", "1d", 99),
            ("399", "10d", 399),
            ("799", "30d", 799),
        ]
        c.executemany("INSERT OR IGNORE INTO payment_keywords (keyword, plan_key, amount) VALUES (?, ?, ?)", defaults)
    conn.commit()
    conn.close()

def get_setting(key, default=""):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key=?", (key,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else default

def set_setting(key, value):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    conn.close()

def get_keywords():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT keyword, plan_key, amount FROM payment_keywords ORDER BY amount ASC")
    rows = c.fetchall()
    conn.close()
    return rows

def upsert_keyword(keyword, plan_key, amount):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""INSERT INTO payment_keywords (keyword, plan_key, amount)
                 VALUES (?, ?, ?)
                 ON CONFLICT(keyword) DO UPDATE SET plan_key=excluded.plan_key, amount=excluded.amount""",
              (keyword.strip().lower(), plan_key, int(amount)))
    conn.commit()
    conn.close()

def match_keyword(text):
    if not text:
        return None
    low = text.lower()
    for kw, pkey, amt in get_keywords():
        if kw and kw in low:
            return (kw, pkey, amt)
    return None

def is_owner(user_id):
    return user_id in OWNER_IDS

def has_access(user_id):
    if is_owner(user_id):
        return True
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT expiry_ts FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    return bool(row and row[0] > time.time())

def grant_access(user_id, plan_key, duration_sec):
    expiry = time.time() + duration_sec
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""INSERT INTO users (user_id, plan_key, expiry_ts, expired_notified)
                 VALUES (?, ?, ?, 0)
                 ON CONFLICT(user_id) DO UPDATE SET
                 plan_key=excluded.plan_key,
                 expiry_ts=excluded.expiry_ts,
                 expired_notified=0""", (user_id, plan_key, expiry))
    conn.commit()
    conn.close()
    return expiry

def revoke_access(user_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE users SET expiry_ts=0, expired_notified=1 WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()

def register_user(user):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
              (user.id, f"@{user.username}" if user.username else str(user.id)))
    conn.commit()
    conn.close()

def inc_user_stat(user_id, field, amount=1):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(f"UPDATE users SET {field} = COALESCE({field}, 0) + ? WHERE user_id=?", (amount, user_id))
    if field == "requests_sent":
        day_key = time.strftime("%Y-%m-%d", time.localtime())
        c.execute("""INSERT INTO daily_stats (day_key, joins_votes) VALUES (?, ?)
                     ON CONFLICT(day_key) DO UPDATE SET joins_votes = joins_votes + excluded.joins_votes""",
                  (day_key, int(amount)))
    conn.commit()
    conn.close()

def get_today_joins_votes():
    day_key = time.strftime("%Y-%m-%d", time.localtime())
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT joins_votes FROM daily_stats WHERE day_key=?", (day_key,))
    row = c.fetchone()
    conn.close()
    return int(row[0]) if row else 0

def format_uptime():
    elapsed = int(max(0, time.time() - START_TIME))
    hrs = elapsed // 3600
    mins = (elapsed % 3600) // 60
    return f"{hrs}𝐇 {mins}𝐌"

def get_all_users():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    rows = [r[0] for r in c.fetchall()]
    conn.close()
    return rows

def save_session(phone, session_str, added_by):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""INSERT OR REPLACE INTO sessions (phone, session_str, added_by, locked)
                 VALUES (?, ?, ?, 1)""", (phone, session_str, added_by))
    conn.commit()
    conn.close()

def get_all_sessions():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT phone, session_str FROM sessions")
    rows = c.fetchall()
    conn.close()
    return rows

def notify_owners(text):
    for oid in OWNER_IDS:
        try:
            bot.send_message(oid, text)
        except Exception:
            pass

init_db()
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

# Async loop for Telethon
BG_LOOP = asyncio.new_event_loop()
def start_bg_loop(loop):
    asyncio.set_event_loop(loop)
    loop.run_forever()
threading.Thread(target=start_bg_loop, args=(BG_LOOP,), daemon=True).start()

def run_async(coro):
    return asyncio.run_coroutine_threadsafe(coro, BG_LOOP)

# ==========================================================
#   𝐕𝐂 𝐄𝐍𝐆𝐈𝐍𝐄 𝐒𝐄𝐓𝐔𝐏 (pytgcalls / ntgcalls + Telethon fallback)
# ==========================================================
try:
    from pytgcalls import PyTgCalls
    from pytgcalls.types import MediaStream, AudioQuality
    HAS_PYTGCALLS = True
except Exception:
    PyTgCalls = None
    MediaStream = None
    AudioQuality = None
    HAS_PYTGCALLS = False

VC_JOIN_DELAY_SEC = 1.5
VC_LAST_ERRORS = []
VC_CALL_CLIENTS = {}
STOP_FLAGS = {"m2m": False, "reaction": False, "vc": False}
USER_STATE = {}
TEMP_CLIENTS = {}
ACTIVE_VC_SESSIONS = []
VC_LOOP_STARTED = False

# ==========================================================
#   𝐓𝐄𝐋𝐄𝐓𝐇𝐎𝐍 𝐇𝐄𝐋𝐏𝐄𝐑𝐒
# ==========================================================
def parse_tg_link(link: str):
    cleaned = link.strip().replace("https://", "").replace("http://", "")
    if cleaned.startswith("t.me/"):
        cleaned = cleaned[5:]
    if cleaned.startswith("joinchat/") or cleaned.startswith("+"):
        invite_hash = cleaned.replace("joinchat/", "").lstrip("+").split("?")[0]
        return ("invite", invite_hash, None)
    parts = [p for p in cleaned.split("/") if p]
    if not parts:
        return ("public", "", None)
    if parts[0] == "c" and len(parts) >= 2 and parts[1].isdigit():
        chan_peer = PeerChannel(int(parts[1]))
        msg_id = int(parts[2].split("?")[0]) if len(parts) >= 3 and parts[2].split("?")[0].isdigit() else None
        return ("private_channel", chan_peer, msg_id)
    chat = parts[0].lstrip("@")
    msg_id = int(parts[1].split("?")[0]) if len(parts) >= 2 and parts[1].split("?")[0].isdigit() else None
    return ("public", chat, msg_id)

async def resolve_peer_safely(tc: TelegramClient, parsed):
    kind, target, _ = parsed
    if kind == "private_channel":
        try:
            return await tc.get_input_entity(target)
        except Exception:
            await tc.get_dialogs(limit=30)
            return await tc.get_input_entity(target)
    if kind == "invite":
        try:
            await tc(ImportChatInviteRequest(hash=target))
        except (InviteRequestSentError, UserAlreadyParticipantError):
            pass
        dialogs = await tc.get_dialogs(limit=25)
        for d in dialogs:
            if d.is_channel or d.is_group:
                return d.input_entity
        raise ValueError("Invite chat not accessible")
    try:
        return await tc.get_input_entity(target)
    except Exception:
        try:
            await tc(JoinChannelRequest(channel=target))
        except (InviteRequestSentError, UserAlreadyParticipantError):
            pass
        return await tc.get_input_entity(target)

async def leave_and_rejoin_with_client(tc: TelegramClient, parsed):
    kind, target, _ = parsed
    try:
        if kind == "invite":
            try:
                await tc(ImportChatInviteRequest(hash=target))
            except UserAlreadyParticipantError:
                dialogs = await tc.get_dialogs(limit=30)
                for d in dialogs:
                    if d.is_channel or d.is_group:
                        try:
                            await tc(LeaveChannelRequest(channel=d.input_entity))
                            await asyncio.sleep(1.0)
                        except Exception:
                            pass
                        break
                await tc(ImportChatInviteRequest(hash=target))
        else:
            ent = await tc.get_entity(target) if kind == "private_channel" else target
            try:
                await tc(LeaveChannelRequest(channel=ent))
                await asyncio.sleep(1.0)
            except Exception:
                pass
            await tc(JoinChannelRequest(channel=ent))
    except (InviteRequestSentError, UserAlreadyParticipantError):
        pass

async def resolve_vc_entity(tc: TelegramClient, parsed):
    kind, target, _ = parsed
    if kind == "invite":
        try:
            await tc(ImportChatInviteRequest(hash=target))
        except (InviteRequestSentError, UserAlreadyParticipantError):
            pass
        dialogs = await tc.get_dialogs(limit=30)
        for d in dialogs:
            if d.is_channel or d.is_group:
                return d.entity
        raise ValueError("Invite chat entity not found")
    if kind == "private_channel":
        try:
            return await tc.get_entity(target)
        except Exception:
            await tc.get_dialogs(limit=30)
            return await tc.get_entity(target)
    try:
        await tc(JoinChannelRequest(channel=target))
    except (InviteRequestSentError, UserAlreadyParticipantError):
        pass
    try:
        return await tc.get_entity(target)
    except Exception:
        await tc.get_dialogs(limit=30)
        return await tc.get_entity(target)

async def get_group_call_obj(tc: TelegramClient, parsed):
    entity = await resolve_vc_entity(tc, parsed)
    if isinstance(entity, PeerChannel) or getattr(entity, "megagroup", False) or getattr(entity, "broadcast", False):
        in_peer = await tc.get_input_entity(entity)
        full = await tc(GetFullChannelRequest(channel=in_peer))
        call = getattr(full.full_chat, "call", None)
    else:
        chat_id = getattr(entity, "id", entity)
        full = await tc(GetFullChatRequest(chat_id=chat_id))
        call = getattr(full.full_chat, "call", None)

    if not call:
        raise RuntimeError("Active VC not found in chat")
    return InputGroupCall(id=call.id, access_hash=call.access_hash)

async def join_vc_with_engine(tc: TelegramClient, phone: str, entity, call_obj, me_peer):
    chat_id = getattr(entity, "id", None)
    if HAS_PYTGCALLS and chat_id is not None:
        try:
            call_client = VC_CALL_CLIENTS.get(phone)
            if call_client is None:
                call_client = PyTgCalls(tc)
                await call_client.start()
                VC_CALL_CLIENTS[phone] = call_client
            if "audio.mp3" is not None:
                await call_client.play(chat_id, MediaStream("https://example.com", audio_parameters=AudioQuality.LOW))
                return "pytgcalls"
        except Exception:
            pass
    await tc(JoinGroupCallRequest(
        call=call_obj,
        join_as=me_peer,
        params=DataJSON(data="{}"),
        muted=False,
        video_stopped=True,
    ))
    return "telethon"

async def raise_hand_for_session(entry: dict) -> bool:
    tc = entry["client"]
    call_obj = entry["call"]
    me_peer = entry["peer"]
    try:
        if not tc.is_connected():
            await tc.connect()
        await tc(EditGroupCallParticipantRequest(
            call=call_obj,
            participant=me_peer,
            raise_hand=True,
            muted=False,
        ))
        return True
    except Exception:
        return False

async def vc_hold_and_handup_loop():
    while True:
        await asyncio.sleep(8)
        if not ACTIVE_VC_SESSIONS:
            continue
        for entry in list(ACTIVE_VC_SESSIONS):
            if STOP_FLAGS.get("vc"):
                break
            tc = entry["client"]
            call_obj = entry["call"]
            me_peer = entry["peer"]
            try:
                if not tc.is_connected():
                    await tc.connect()
                await tc(JoinGroupCallRequest(
                    call=call_obj,
                    join_as=me_peer,
                    params=DataJSON(data="{}"),
                    muted=False,
                    video_stopped=True,
                ))
                await tc(EditGroupCallParticipantRequest(
                    call=call_obj,
                    participant=me_peer,
                    raise_hand=True,
                    muted=False,
                ))
            except Exception:
                pass

def ensure_vc_loop():
    global VC_LOOP_STARTED
    if not VC_LOOP_STARTED:
        VC_LOOP_STARTED = True
        run_async(vc_hold_and_handup_loop())

# ==========================================================
#   𝐊𝐄𝐘𝐁𝐎𝐀𝐑𝐃𝐒 (No Add Account for non-access users, no red/green clutter)
# ==========================================================
def no_access_markup():
    m = types.InlineKeyboardMarkup(row_width=1)
    for k, p in PLANS.items():
        m.add(types.InlineKeyboardButton(p["label"], callback_data=f"buy_{k}"))
    o1 = get_setting("owner_1", OWNER_1_USERNAME).lstrip("@")
    o2 = get_setting("owner_2", OWNER_2_USERNAME).lstrip("@")
    m.row(
        types.InlineKeyboardButton("👑 𝐂𝐨𝐧𝐭𝐚𝐜𝐭 𝐎𝐰𝐧𝐞𝐫 𝟏", url=f"https://t.me/{o1}"),
        types.InlineKeyboardButton("👑 𝐂𝐨𝐧𝐭𝐚𝐜𝐭 𝐎𝐰𝐧𝐞𝐫 𝟐", url=f"https://t.me/{o2}"),
    )
    return m

def main_menu_markup(user_id):
    m = types.InlineKeyboardMarkup(row_width=2)
    m.add(types.InlineKeyboardButton("➕ 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", callback_data="add_acc"))
    m.add(
        types.InlineKeyboardButton("🚀 𝐉𝐎𝐈𝐍 / 𝐑𝐄𝐐𝐔𝐄𝐒𝐓", callback_data="act_m2m"),
        types.InlineKeyboardButton("📥 𝐋𝐄𝐀𝐕𝐄 𝐂𝐇𝐀𝐓", callback_data="act_leave_chat"),
    )
    m.add(
        types.InlineKeyboardButton("🎙️ 𝐉𝐎𝐈𝐍 𝐕𝐂", callback_data="act_vc"),
        types.InlineKeyboardButton("✋ 𝐇𝐀𝐍𝐃 𝐔𝐏 𝐕𝐂", callback_data="act_hand_up"),
    )
    m.add(
        types.InlineKeyboardButton("⚡ 𝐑𝐄𝐀𝐂𝐓 + 𝐕𝐈𝐄𝐖", callback_data="act_reaction"),
        types.InlineKeyboardButton("💥 𝐌𝐔𝐋𝐓𝐈 𝐑𝐄𝐀𝐂𝐓", callback_data="act_multi_react"),
    )
    m.add(
        types.InlineKeyboardButton("🗳️ 𝐀𝐔𝐓𝐎 𝐏𝐎𝐋𝐋 𝐕𝐎𝐓𝐄", callback_data="act_poll"),
        types.InlineKeyboardButton("📋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 𝐋𝐈𝐒𝐓", callback_data="acc_list"),
    )
    m.add(
        types.InlineKeyboardButton("⏳ 𝐌𝐲 𝐏𝐥𝐚𝐧 𝐒𝐭𝐚𝐭𝐮𝐬", callback_data="my_plan"),
        types.InlineKeyboardButton("🛑 𝐒𝐓𝐎𝐏 𝐀𝐋𝐋", callback_data="act_stop_all"),
    )
    if is_owner(user_id):
        m.add(
            types.InlineKeyboardButton("📸 𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓", callback_data="own_broadcast"),
            types.InlineKeyboardButton("💳 𝐒𝐄𝐓 𝐐𝐑", callback_data="own_set_qr"),
        )
        m.add(
            types.InlineKeyboardButton("🔑 𝐒𝐄𝐓 𝐊𝐄𝐘𝐖𝐎𝐑𝐃", callback_data="own_set_kw"),
            types.InlineKeyboardButton("👥 𝐀𝐂𝐓𝐈𝐕𝐄 𝐔𝐒𝐄𝐑𝐒", callback_data="own_users"),
        )
        m.add(
            types.InlineKeyboardButton("➕ 𝐆𝐈𝐕𝐄 𝐀𝐂𝐂𝐄𝐒𝐒", callback_data="own_grant"),
            types.InlineKeyboardButton("🗑️ 𝐑𝐄𝐌𝐎𝐕𝐄 𝐀𝐂𝐂𝐄𝐒𝐒", callback_data="own_revoke"),
        )
        m.add(
            types.InlineKeyboardButton("💾 𝐁𝐀𝐂𝐊𝐔𝐏 𝐃𝐁", callback_data="own_backup_db"),
            types.InlineKeyboardButton("🧹 𝐂𝐋𝐄𝐀𝐑 𝐃𝐄𝐀𝐃 𝐈𝐃𝐒", callback_data="own_remove_dead"),
        )
    return m

def stop_markup(target="all"):
    m = types.InlineKeyboardMarkup()
    m.add(types.InlineKeyboardButton("🛑 𝐒𝐓𝐎𝐏", callback_data=f"act_stop_{target}"))
    return m

# ==========================================================
#   𝐀𝐔𝐓𝐎-𝐄𝐗𝐏𝐈𝐑𝐘 𝐂𝐇𝐄𝐂𝐊𝐄𝐑
# ==========================================================
def expiry_watcher():
    while True:
        try:
            now = time.time()
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("""SELECT user_id, plan_key FROM users
                         WHERE expiry_ts > 0 AND expiry_ts <= ? AND expired_notified = 0""", (now,))
            expired_users = c.fetchall()
            for uid, pkey in expired_users:
                c.execute("UPDATE users SET expiry_ts=0, expired_notified=1 WHERE user_id=?", (uid,))
                plan_name = PLANS.get(pkey, {}).get("label", "𝐏𝐥𝐚𝐧")
                try:
                    bot.send_message(
                        uid,
                        f"━━━━━━━━━━━━━━━━━━━━\n"
                        f"⚠️ <b>बड़ा नोटिस: आपका प्लान खत्म हो गया है!</b>\n"
                        f"━━━━━━━━━━━━━━━━━━━━\n\n"
                        f"<b>𝐏𝐥𝐚𝐧:</b> <b>{plan_name}</b>\n"
                        f"<b>आपका 𝐀𝐜𝐜𝐞𝐬𝐬 अपने-आप हटा दिया गया है।</b>",
                        reply_markup=no_access_markup()
                    )
                except Exception:
                    pass
            conn.commit()
            conn.close()
        except Exception as e:
            print("Expiry watcher error:", e)
        time.sleep(20)

# ==========================================================
#   /𝐬𝐭𝐚𝐫𝐭
# ==========================================================
@bot.message_handler(commands=["start"])
def cmd_start(message):
    register_user(message.from_user)
    uid = message.from_user.id
    uname = message.from_user.first_name or "User"
    username = f"@{message.from_user.username}" if message.from_user.username else "No Username"
    o1 = get_setting("owner_1", OWNER_1_USERNAME)
    o2 = get_setting("owner_2", OWNER_2_USERNAME)
    sessions_count = len(get_all_sessions())
    has_acc = has_access(uid)

    if not is_owner(uid):
        notify_owners(
            f"🔔 <b>𝐔𝐒𝐄𝐑 𝐒𝐓𝐀𝐑𝐓𝐄𝐃 𝐁𝐎𝐓!</b>\n"
            f"👤 <b>𝐍𝐚𝐦𝐞:</b> {uname} ({username})\n"
            f"🆔 <b>𝐈𝐃:</b> <code>{uid}</code>\n"
            f"🛡️ <b>𝐀𝐜𝐜𝐞𝐬𝐬:</b> {'APPROVED' if has_acc else 'NO ACCESS'}\n"
            f"📱 <b>𝐈𝐃𝐬 𝐀𝐝𝐝𝐞𝐝:</b> <code>{sessions_count}</code>"
        )

    if not has_acc:
        no_access_msg = (
            "━━━━━━━━━━━━━━━━━━━━\n"
            "⛔ <b>𝐀𝐚𝐩𝐤𝐞 𝐏𝐚𝐚𝐬 𝐀𝐜𝐜𝐞𝐬𝐬 𝐍𝐚𝐡𝐢 𝐇𝐚𝐢!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "✨ <b>𝐊𝐫𝐢𝐩𝐲𝐚 𝐤𝐚𝐫𝐤𝐞 𝐧𝐞𝐞𝐜𝐡𝐞 𝐬𝐞 𝐏𝐥𝐚𝐧 𝐜𝐡𝐮𝐧𝐞𝐧 𝐲𝐚 𝐎𝐰𝐧𝐞𝐫 𝐬𝐞 𝐂𝐨𝐧𝐭𝐚𝐜𝐭 𝐤𝐚𝐫𝐞𝐧.</b>"
        )
        bot.send_message(
            message.chat.id,
            no_access_msg,
            reply_markup=no_access_markup()
        )
        return

    today_jv = get_today_joins_votes()
    uptime_str = format_uptime()
    header = (
        f"💀 <b>𝐓𝐎𝐓𝐀𝐋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 :</b> <code>{sessions_count}</code>\n"
        f"⚡ <b>𝐓𝐎𝐃𝐀𝐘 𝐉𝐎𝐈𝐍𝐒/𝐕𝐎𝐓𝐄𝐒 :</b> <code>{today_jv}</code>\n"
        f"🎙️ <b>𝐕𝐎𝐈𝐂𝐄 𝐂𝐇𝐀𝐓𝐒 :</b> <code>{len(ACTIVE_VC_SESSIONS)}</code>\n"
        f"⏱️ <b>𝐔𝐏𝐓𝐈𝐌𝐄 :</b> <code>{uptime_str}</code>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
    )

    bot.send_message(
        message.chat.id,
        header + "✅ <b>𝐀𝐜𝐜𝐞𝐬𝐬 𝐀𝐜𝐭𝐢𝐯𝐞!</b>",
        reply_markup=main_menu_markup(uid)
    )

# ==========================================================
#   𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 (Direct prompts, no extra clutter)
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "add_acc")
def cb_add_acc(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔ Access नहीं है!", show_alert=True)
    uid = call.from_user.id
    USER_STATE[uid] = {"step": "ask_phone"}
    bot.send_message(call.message.chat.id, "📱 <b>𝐍𝐔𝐌𝐁𝐄𝐑:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "ask_phone")
def handle_ask_phone(message):
    uid = message.from_user.id
    phone = message.text.strip().replace(" ", "")
    if not phone.startswith("+"):
        phone = "+" + phone

    async def _send_code():
        tc = TelegramClient(StringSession(), API_ID, API_HASH)
        await tc.connect()
        sent = await tc.send_code_request(phone)
        TEMP_CLIENTS[uid] = {"client": tc, "phone": phone, "phone_code_hash": sent.phone_code_hash}

    try:
        run_async(_send_code()).result(timeout=30)
        USER_STATE[uid] = {"step": "ask_otp"}
        bot.reply_to(message, "📩 <b>𝐎𝐓𝐏:</b>")
    except Exception as e:
        USER_STATE.pop(uid, None)
        bot.reply_to(message, f"❌ <code>{e}</code>")

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "ask_otp")
def handle_ask_otp(message):
    uid = message.from_user.id
    otp = message.text.strip().replace(" ", "").replace("-", "")
    info = TEMP_CLIENTS.get(uid)
    if not info:
        USER_STATE.pop(uid, None)
        return bot.reply_to(message, "❌ <b>𝐄𝐗𝐏𝐈𝐑𝐄𝐃</b>")

    async def _sign_in():
        tc = info["client"]
        await tc.sign_in(phone=info["phone"], code=otp, phone_code_hash=info["phone_code_hash"])
        s_str = tc.session.save()
        await tc.disconnect()
        return s_str

    try:
        s_str = run_async(_sign_in()).result(timeout=30)
        phone = info["phone"]
        save_session(phone, s_str, uid)
        inc_user_stat(uid, "ids_added", 1)
        TEMP_CLIENTS.pop(uid, None)
        USER_STATE.pop(uid, None)
        notify_owners(f"➕ <b>𝐈𝐃 𝐀𝐃𝐃𝐄𝐃:</b> <code>{phone}</code> (Total: <code>{len(get_all_sessions())}</code>)")
        bot.reply_to(message, f"✅ <code>{phone}</code>", reply_markup=main_menu_markup(uid))
    except SessionPasswordNeededError:
        USER_STATE[uid] = {"step": "ask_2fa"}
        bot.reply_to(message, "🔐 <b>𝟐𝐅𝐀:</b>")
    except Exception as e:
        TEMP_CLIENTS.pop(uid, None)
        USER_STATE.pop(uid, None)
        bot.reply_to(message, f"❌ <code>{e}</code>")

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "ask_2fa")
def handle_ask_2fa(message):
    uid = message.from_user.id
    pwd = message.text.strip()
    info = TEMP_CLIENTS.get(uid)
    if not info:
        USER_STATE.pop(uid, None)
        return bot.reply_to(message, "❌ <b>𝐄𝐗𝐏𝐈𝐑𝐄𝐃</b>")

    async def _sign_in_2fa():
        tc = info["client"]
        await tc.sign_in(password=pwd)
        s_str = tc.session.save()
        await tc.disconnect()
        return s_str

    try:
        s_str = run_async(_sign_in_2fa()).result(timeout=30)
        phone = info["phone"]
        save_session(phone, s_str, uid)
        inc_user_stat(uid, "ids_added", 1)
        TEMP_CLIENTS.pop(uid, None)
        USER_STATE.pop(uid, None)
        notify_owners(f"➕ <b>𝐈𝐃 𝐀𝐃𝐃𝐄𝐃 (𝟐𝐅𝐀):</b> <code>{phone}</code> (Total: <code>{len(get_all_sessions())}</code>)")
        bot.reply_to(message, f"✅ <code>{phone}</code>", reply_markup=main_menu_markup(uid))
    except Exception as e:
        TEMP_CLIENTS.pop(uid, None)
        USER_STATE.pop(uid, None)
        bot.reply_to(message, f"❌ <code>{e}</code>")

@bot.callback_query_handler(func=lambda c: c.data == "acc_list")
def cb_acc_list(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔ Access नहीं है!", show_alert=True)
    sessions = get_all_sessions()
    if not sessions:
        return bot.send_message(call.message.chat.id, "📭 <b>𝟎</b>")
    lines = "\n".join([f"🔹 <code>{p}</code>" for p, _ in sessions])
    bot.send_message(call.message.chat.id, f"📋 <b>𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 ({len(sessions)}):</b>\n\n{lines}")
    bot.answer_callback_query(call.id)

# ==========================================================
#   𝐊𝐄𝐘𝐖𝐎𝐑𝐃 𝐒𝐄𝐓 & 𝐐𝐑 𝐒𝐄𝐓 & 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐍𝐎𝐓𝐈𝐅𝐈𝐂𝐀𝐓𝐈𝐎𝐍
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "own_set_kw")
def cb_set_kw(call):
    if not is_owner(call.from_user.id):
        return
    kws = get_keywords()
    kw_text = "\n".join([f"• <code>{k}</code> → {p} (₹{a})" for k, p, a in kws])
    USER_STATE[call.from_user.id] = {"step": "set_kw"}
    bot.send_message(
        call.message.chat.id,
        f"🔑 <b>𝐊𝐄𝐘𝐖𝐎𝐑𝐃 𝐒𝐄𝐓</b>\n{kw_text}\n\n<b>Format:</b> <code>keyword 3h|1d|10d|30d amount</code>"
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and is_owner(m.from_user.id) and USER_STATE.get(m.from_user.id, {}).get("step") == "set_kw")
def handle_set_kw(message):
    parts = message.text.strip().split()
    if len(parts) < 3 or parts[1] not in PLANS or not parts[2].isdigit():
        return bot.reply_to(message, "❌ <code>keyword 3h|1d|10d|30d amount</code>")
    kw, pkey, amt = parts[0], parts[1], int(parts[2])
    upsert_keyword(kw, pkey, amt)
    USER_STATE.pop(message.from_user.id, None)
    bot.reply_to(message, f"✅ <code>{kw}</code> → <b>{pkey}</b> (₹{amt})")

@bot.callback_query_handler(func=lambda c: c.data == "own_set_qr")
def cb_set_qr(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "set_qr"}
    bot.send_message(call.message.chat.id, "💳 <b>𝐐𝐑:</b>")
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("buy_"))
def cb_buy_plan(call):
    plan_key = call.data.replace("buy_", "")
    plan = PLANS.get(plan_key)
    if not plan:
        return
    uid = call.from_user.id
    USER_STATE[uid] = {"step": "wait_payment_proof", "plan_key": plan_key}
    qr_file_id = get_setting("qr_file_id", "")
    caption = f"💳 <b>{plan['label']}</b> — <b>₹{plan['price']}</b>"
    if qr_file_id:
        bot.send_photo(call.message.chat.id, qr_file_id, caption=caption)
    else:
        bot.send_message(call.message.chat.id, caption, reply_markup=no_access_markup())
    bot.answer_callback_query(call.id)

@bot.message_handler(content_types=["photo"])
def handle_photos(message):
    uid = message.from_user.id
    state = USER_STATE.get(uid, {})

    if is_owner(uid) and state.get("step") == "set_qr":
        set_setting("qr_file_id", message.photo[-1].file_id)
        USER_STATE.pop(uid, None)
        return bot.reply_to(message, "✅ <b>𝐐𝐑 𝐒𝐀𝐕𝐄𝐃</b>")

    if is_owner(uid) and state.get("step") == "broadcast":
        file_id = message.photo[-1].file_id
        caption = message.caption or ""
        USER_STATE.pop(uid, None)
        send_broadcast_to_all(file_id=file_id, text=caption, owner_chat_id=message.chat.id)
        return

    if state.get("step") == "wait_payment_proof":
        plan_key = state["plan_key"]
        photo_id = message.photo[-1].file_id
        utr = (message.caption or "").strip()
        kw_match = match_keyword(utr)
        if kw_match:
            plan_key = kw_match[1]
        if utr:
            submit_payment_to_owners(uid, plan_key, photo_id, utr, message.chat.id)
            USER_STATE.pop(uid, None)
        else:
            USER_STATE[uid] = {"step": "wait_utr", "plan_key": plan_key, "photo_id": photo_id}
            bot.reply_to(message, "🧾 <b>𝐔𝐓𝐑:</b>")

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "wait_utr")
def handle_utr_text(message):
    uid = message.from_user.id
    state = USER_STATE.pop(uid)
    utr = message.text.strip()
    plan_key = state["plan_key"]
    kw_match = match_keyword(utr)
    if kw_match:
        plan_key = kw_match[1]
    submit_payment_to_owners(uid, plan_key, state["photo_id"], utr, message.chat.id)

def submit_payment_to_owners(user_id, plan_key, photo_id, utr, user_chat_id):
    plan = PLANS[plan_key]
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO payments (user_id, plan_key, utr, photo_file_id) VALUES (?, ?, ?, ?)",
              (user_id, plan_key, utr, photo_id))
    pay_id = c.lastrowid
    conn.commit()
    conn.close()

    bot.send_message(user_chat_id, "⏳ <b>𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐒𝐄𝐍𝐓</b>")
    m = types.InlineKeyboardMarkup()
    m.row(
        types.InlineKeyboardButton("✅ 𝐀𝐩𝐩𝐫𝐨𝐯𝐞", callback_data=f"pay_ok_{pay_id}"),
        types.InlineKeyboardButton("❌ 𝐑𝐞𝐣𝐞𝐜𝐭", callback_data=f"pay_no_{pay_id}"),
    )
    info = f"💰 <b>𝐏𝐀𝐘𝐌𝐄𝐍𝐓 #{pay_id}</b>\n👤 <code>{user_id}</code>\n💎 <b>{plan['label']}</b>\n🧾 <code>{utr}</code>"
    for oid in OWNER_IDS:
        try:
            bot.send_photo(oid, photo_id, caption=info, reply_markup=m)
        except Exception:
            pass

@bot.callback_query_handler(func=lambda c: c.data.startswith("pay_ok_") or c.data.startswith("pay_no_"))
def cb_payment_decision(call):
    if not is_owner(call.from_user.id):
        return
    approve = call.data.startswith("pay_ok_")
    pay_id = int(call.data.split("_")[-1])
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT user_id, plan_key, status FROM payments WHERE id=?", (pay_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        return
    uid, plan_key, status = row
    if status != "pending":
        conn.close()
        return bot.answer_callback_query(call.id, "Done")
    c.execute("UPDATE payments SET status=? WHERE id=?", ("approved" if approve else "rejected", pay_id))
    conn.commit()
    conn.close()

    if approve:
        plan = PLANS[plan_key]
        grant_access(uid, plan_key, plan["seconds"])
        bot.send_message(uid, f"✅ <b>𝐀𝐂𝐂𝐄𝐒𝐒 𝐀𝐂𝐓𝐈𝐕𝐄</b> — <b>{plan['label']}</b>", reply_markup=main_menu_markup(uid))
        bot.answer_callback_query(call.id, "✅ Approved")
    else:
        bot.send_message(uid, "❌ <b>𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐑𝐄𝐉𝐄𝐂𝐓𝐄𝐃</b>", reply_markup=no_access_markup())
        bot.answer_callback_query(call.id, "❌ Rejected")

# ==========================================================
#   𝐎𝐖𝐍𝐄𝐑 𝐓𝐎𝐎𝐋𝐒 & 𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓 (Photo / Video / Text)
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "own_grant")
def cb_own_grant(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "grant_uid"}
    bot.send_message(call.message.chat.id, "🆔 <b>𝐔𝐒𝐄𝐑 𝐈𝐃:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and is_owner(m.from_user.id) and USER_STATE.get(m.from_user.id, {}).get("step") == "grant_uid")
def handle_grant_uid(message):
    if not message.text.strip().isdigit():
        return
    target = int(message.text.strip())
    USER_STATE.pop(message.from_user.id, None)
    grant_access(target, "30d", PLANS["30d"]["seconds"])
    bot.reply_to(message, f"✅ <code>{target}</code>")
    try:
        bot.send_message(target, "✅ <b>𝐀𝐂𝐂𝐄𝐒𝐒 𝐀𝐂𝐓𝐈𝐕𝐄</b>", reply_markup=main_menu_markup(target))
    except Exception:
        pass

@bot.callback_query_handler(func=lambda c: c.data == "own_revoke")
def cb_own_revoke(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "revoke_uid"}
    bot.send_message(call.message.chat.id, "🗑️ <b>𝐔𝐒𝐄𝐑 𝐈𝐃:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and is_owner(m.from_user.id) and USER_STATE.get(m.from_user.id, {}).get("step") == "revoke_uid")
def handle_revoke_uid(message):
    if not message.text.strip().isdigit():
        return
    target = int(message.text.strip())
    if is_owner(target):
        return
    USER_STATE.pop(message.from_user.id, None)
    revoke_access(target)
    bot.reply_to(message, f"🗑️ <code>{target}</code>")
    try:
        bot.send_message(target, "⛔ <b>𝐀𝐂𝐂𝐄𝐒𝐒 𝐑𝐄𝐌𝐎𝐕𝐄𝐃</b>", reply_markup=no_access_markup())
    except Exception:
        pass

@bot.callback_query_handler(func=lambda c: c.data == "own_broadcast")
def cb_owner_broadcast(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "broadcast"}
    bot.send_message(call.message.chat.id, "📸 <b>𝐏𝐇𝐎𝐓𝐎 / 𝐕𝐈𝐃𝐄𝐎 / 𝐓𝐄𝐗𝐓:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(content_types=["video"])
def handle_video_broadcast(message):
    uid = message.from_user.id
    if is_owner(uid) and USER_STATE.get(uid, {}).get("step") == "broadcast":
        USER_STATE.pop(uid, None)
        send_broadcast_to_all(file_id=message.video.file_id, text=message.caption or "", owner_chat_id=message.chat.id, media_type="video")

@bot.message_handler(func=lambda m: m.text is not None and is_owner(m.from_user.id) and USER_STATE.get(m.from_user.id, {}).get("step") == "broadcast")
def handle_broadcast_text(message):
    USER_STATE.pop(message.from_user.id, None)
    send_broadcast_to_all(file_id=None, text=message.text, owner_chat_id=message.chat.id, media_type="text")

def send_broadcast_to_all(file_id, text, owner_chat_id, media_type="photo"):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO broadcasts (created_at) VALUES (?)", (time.time(),))
    bid = c.lastrowid
    conn.commit()
    conn.close()

    seen_btn = types.InlineKeyboardMarkup()
    seen_btn.add(types.InlineKeyboardButton("✅ देख लिया", callback_data=f"seen_{bid}"))

    sent = 0
    for uid in get_all_users():
        try:
            if media_type == "video" and file_id:
                bot.send_video(uid, file_id, caption=f"<b>{text}</b>" if text else "", reply_markup=seen_btn)
            elif file_id:
                bot.send_photo(uid, file_id, caption=f"<b>{text}</b>" if text else "", reply_markup=seen_btn)
            else:
                bot.send_message(uid, f"<b>{text}</b>", reply_markup=seen_btn)
            sent += 1
        except Exception:
            pass
    bot.send_message(owner_chat_id, f"✅ <b>#{bid} — {sent}</b>")

@bot.callback_query_handler(func=lambda c: c.data.startswith("seen_"))
def cb_seen_broadcast(call):
    bid = int(call.data.split("_")[1])
    uid = call.from_user.id
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO broadcast_seen (broadcast_id, user_id) VALUES (?, ?)", (bid, uid))
    inserted = c.rowcount > 0
    c.execute("SELECT COUNT(*) FROM broadcast_seen WHERE broadcast_id=?", (bid,))
    total_seen = c.fetchone()[0]
    conn.commit()
    conn.close()
    bot.answer_callback_query(call.id, "✅")
    if inserted:
        for oid in OWNER_IDS:
            try:
                bot.send_message(oid, f"👁️ <b>#{bid} — {total_seen}</b>")
            except Exception:
                pass

@bot.callback_query_handler(func=lambda c: c.data == "own_users")
def cb_own_users(call):
    if not is_owner(call.from_user.id):
        return
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users WHERE expiry_ts > ?", (time.time(),))
    active = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM users")
    total = c.fetchone()[0]
    conn.close()
    bot.answer_callback_query(call.id, f"Total: {total} | Active: {active}", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data == "own_backup_db")
def cb_own_backup(call):
    if not is_owner(call.from_user.id):
        return
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "rb") as f:
            bot.send_document(call.message.chat.id, f)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data == "own_remove_dead")
def cb_own_remove_dead(call):
    if not is_owner(call.from_user.id):
        return
    sessions = get_all_sessions()
    if not sessions:
        return bot.answer_callback_query(call.id, "0", show_alert=True)
    status = bot.send_message(call.message.chat.id, "🧹...")

    async def _clean():
        dead, alive = [], 0
        for phone, s_str in sessions:
            tc = TelegramClient(StringSession(s_str), API_ID, API_HASH)
            try:
                await tc.connect()
                if not await tc.is_user_authorized():
                    dead.append(phone)
                else:
                    await tc.get_me()
                    alive += 1
            except Exception:
                dead.append(phone)
            finally:
                try:
                    await tc.disconnect()
                except Exception:
                    pass
        if dead:
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.executemany("DELETE FROM sessions WHERE phone=?", [(p,) for p in dead])
            conn.commit()
            conn.close()
        return alive, len(dead)

    def _run():
        alive, removed = run_async(_clean()).result(timeout=120)
        bot.edit_message_text(f"✅ <code>{alive}</code> | ❌ <code>{removed}</code>", call.message.chat.id, status.message_id)

    threading.Thread(target=_run, daemon=True).start()
    bot.answer_callback_query(call.id)

# ==========================================================
#   𝐌𝟐𝐌 (𝐋𝐢𝐧𝐤 → 𝐃𝐞𝐥𝐚𝐲 → 𝐂𝐨𝐮𝐧𝐭 → 𝐏𝐫𝐨𝐜𝐞𝐬𝐬𝐢𝐧𝐠 + 𝐒𝐓𝐎𝐏)
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "act_m2m")
def cb_act_m2m(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔", show_alert=True)
    if not get_all_sessions():
        return bot.send_message(call.message.chat.id, "❌ <b>𝟎 𝐈𝐃𝐬</b>")
    USER_STATE[call.from_user.id] = {"step": "m2m_link"}
    bot.send_message(call.message.chat.id, "🔗 <b>𝐋𝐈𝐍𝐊:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "m2m_link")
def handle_m2m_link(message):
    uid = message.from_user.id
    USER_STATE[uid] = {"step": "m2m_delay", "link": message.text.strip()}
    bot.reply_to(message, "⏱️ <b>𝐃𝐄𝐋𝐀𝐘 (𝐒𝐄𝐂):</b>")

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "m2m_delay")
def handle_m2m_delay(message):
    uid = message.from_user.id
    delay = float(message.text.strip()) if message.text.strip().replace(".", "", 1).isdigit() else 0.0
    USER_STATE[uid]["delay"] = max(0.0, delay)
    USER_STATE[uid]["step"] = "m2m_count"
    avail = len(get_all_sessions())
    bot.reply_to(message, f"🔢 <b>𝐂𝐎𝐔𝐍𝐓 ({avail}):</b>")

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "m2m_count")
def handle_m2m_count(message):
    uid = message.from_user.id
    state = USER_STATE.pop(uid)
    sessions = get_all_sessions()
    count = int(message.text.strip()) if message.text.strip().isdigit() else len(sessions)
    count = max(1, min(count, len(sessions)))
    target_sessions = sessions[:count]
    delay = state["delay"]
    channel = state["link"]
    parsed = parse_tg_link(channel)

    STOP_FLAGS["m2m"] = False
    status = bot.send_message(message.chat.id, f"⏳ <b>0/{count}</b>", reply_markup=stop_markup("m2m"))

    def _run_m2m():
        async def _work():
            ok, fail = 0, 0
            for idx, (phone, s_str) in enumerate(target_sessions, start=1):
                if STOP_FLAGS.get("m2m"):
                    break
                tc = TelegramClient(StringSession(s_str), API_ID, API_HASH)
                try:
                    await tc.connect()
                    if not await tc.is_user_authorized():
                        fail += 1
                    else:
                        await leave_and_rejoin_with_client(tc, parsed)
                        ok += 1
                except Exception:
                    fail += 1
                finally:
                    try:
                        await tc.disconnect()
                    except Exception:
                        pass
                if idx % 2 == 0 or idx == count:
                    try:
                        bot.edit_message_text(
                            f"⏳ <b>{idx}/{count}</b>\n✅ <code>{ok}</code> | ❌ <code>{fail}</code>",
                            message.chat.id, status.message_id, reply_markup=stop_markup("m2m")
                        )
                    except Exception:
                        pass
                if delay > 0 and idx < count and not STOP_FLAGS.get("m2m"):
                    await asyncio.sleep(delay)
            return ok, fail

        ok, fail = run_async(_work()).result(timeout=600)
        inc_user_stat(uid, "requests_sent", ok)
        bot.edit_message_text(f"✅ <code>{ok}</code> | ❌ <code>{fail}</code>", message.chat.id, status.message_id)

    threading.Thread(target=_run_m2m, daemon=True).start()

# ==========================================================
#   𝐋𝐄𝐀𝐕𝐄 𝐂𝐇𝐀𝐓 (Link → Processing + STOP)
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "act_leave_chat")
def cb_leave_chat(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔", show_alert=True)
    USER_STATE[call.from_user.id] = {"step": "leave_link"}
    bot.send_message(call.message.chat.id, "🔗 <b>𝐋𝐈𝐍𝐊:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "leave_link")
def handle_leave_link(message):
    uid = message.from_user.id
    USER_STATE.pop(uid, None)
    parsed = parse_tg_link(message.text.strip())
    sessions = get_all_sessions()
    STOP_FLAGS["m2m"] = False
    status = bot.send_message(message.chat.id, f"⏳ <b>0/{len(sessions)}</b>", reply_markup=stop_markup("m2m"))

    def _run():
        async def _work():
            ok, fail = 0, 0
            for _, s_str in sessions:
                if STOP_FLAGS.get("m2m"):
                    break
                tc = TelegramClient(StringSession(s_str), API_ID, API_HASH)
                try:
                    await tc.connect()
                    ent = await tc.get_entity(parsed[1]) if parsed[0] != "invite" else parsed[1]
                    await tc(LeaveChannelRequest(channel=ent))
                    ok += 1
                except Exception:
                    fail += 1
                finally:
                    try:
                        await tc.disconnect()
                    except Exception:
                        pass
            return ok, fail
        ok, fail = run_async(_work()).result(timeout=300)
        inc_user_stat(uid, "requests_sent", ok)
        bot.edit_message_text(f"✅ <code>{ok}</code> | ❌ <code>{fail}</code>", message.chat.id, status.message_id)

    threading.Thread(target=_run, daemon=True).start()

# ==========================================================
#   𝐑𝐄𝐀𝐂𝐓𝐈𝐎𝐍 & 𝐌𝐔𝐋𝐓𝐈 𝐑𝐄𝐀𝐂𝐓 (Link → Processing + STOP)
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data in ("act_reaction", "act_multi_react"))
def cb_act_reaction(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔", show_alert=True)
    mode = "multi" if call.data == "act_multi_react" else "single"
    USER_STATE[call.from_user.id] = {"step": "react_link", "mode": mode}
    bot.send_message(call.message.chat.id, "🔗 <b>𝐋𝐈𝐍𝐊:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "react_link")
def handle_react_link(message):
    state = USER_STATE.pop(message.from_user.id)
    parsed = parse_tg_link(message.text.strip())
    if not parsed[2]:
        return bot.reply_to(message, "❌ <b>𝐌𝐒𝐆 𝐈𝐃</b>")
    sessions = get_all_sessions()
    emojis = ["🔥", "❤️", "⚡", "👍", "🎉"] if state["mode"] == "multi" else ["🔥"]
    STOP_FLAGS["reaction"] = False
    status = bot.send_message(message.chat.id, "⏳...", reply_markup=stop_markup("reaction"))

    def _run():
        async def _work():
            ok, fail = 0, 0
            msg_id = parsed[2]
            for _, s_str in sessions:
                if STOP_FLAGS.get("reaction"):
                    break
                tc = TelegramClient(StringSession(s_str), API_ID, API_HASH)
                try:
                    await tc.connect()
                    peer = await resolve_peer_safely(tc, parsed)
                    try:
                        await tc(GetMessagesViewsRequest(peer=peer, id=[msg_id], increment=True))
                    except Exception:
                        pass
                    for em in emojis:
                        if STOP_FLAGS.get("reaction"):
                            break
                        try:
                            await tc(SendReactionRequest(peer=peer, msg_id=msg_id, reaction=[ReactionEmoji(emoticon=em)], big=True))
                        except Exception:
                            pass
                    ok += 1
                except Exception:
                    fail += 1
                finally:
                    try:
                        await tc.disconnect()
                    except Exception:
                        pass
            return ok, fail
        ok, fail = run_async(_work()).result(timeout=300)
        bot.edit_message_text(f"✅ <code>{ok}</code> | ❌ <code>{fail}</code>", message.chat.id, status.message_id)

    threading.Thread(target=_run, daemon=True).start()

# ==========================================================
#   𝐀𝐔𝐓𝐎 𝐏𝐎𝐋𝐋 𝐕𝐎𝐓𝐄 (Link → Option 0 → Processing + STOP)
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "act_poll")
def cb_act_poll(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔", show_alert=True)
    USER_STATE[call.from_user.id] = {"step": "poll_link"}
    bot.send_message(call.message.chat.id, "🔗 <b>𝐋𝐈𝐍𝐊:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "poll_link")
def handle_poll_link(message):
    uid = message.from_user.id
    USER_STATE[uid] = {"step": "poll_opt", "link": message.text.strip()}
    bot.reply_to(message, "🔢 <b>𝐎𝐏𝐓𝐈𝐎𝐍 (1,2,3...):</b>")

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "poll_opt")
def handle_poll_opt(message):
    state = USER_STATE.pop(message.from_user.id)
    opt_idx = max(0, int(message.text.strip()) - 1) if message.text.strip().isdigit() else 0
    parsed = parse_tg_link(state["link"])
    if not parsed[2]:
        return bot.reply_to(message, "❌")
    sessions = get_all_sessions()
    STOP_FLAGS["m2m"] = False
    status = bot.send_message(message.chat.id, "⏳...", reply_markup=stop_markup("m2m"))

    def _run():
        async def _work():
            ok, fail = 0, 0
            for _, s_str in sessions:
                if STOP_FLAGS.get("m2m"):
                    break
                tc = TelegramClient(StringSession(s_str), API_ID, API_HASH)
                try:
                    await tc.connect()
                    peer = await resolve_peer_safely(tc, parsed)
                    opt_bytes = str(opt_idx).encode()
                    await tc(SendVoteRequest(peer=peer, msg_id=parsed[2], options=[opt_bytes]))
                    ok += 1
                except Exception:
                    fail += 1
                finally:
                    try:
                        await tc.disconnect()
                    except Exception:
                        pass
            return ok, fail
        ok, fail = run_async(_work()).result(timeout=300)
        bot.edit_message_text(f"✅ <code>{ok}</code> | ❌ <code>{fail}</code>", message.chat.id, status.message_id)

    threading.Thread(target=_run, daemon=True).start()

# ==========================================================
#   𝐕𝐂 𝐉𝐎𝐈𝐍 (Link → Count → Processing + STOP) & 𝐇𝐀𝐍𝐃 𝐔𝐏
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "act_vc")
def cb_act_vc(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔", show_alert=True)
    if not get_all_sessions():
        return bot.send_message(call.message.chat.id, "❌ <b>𝟎 𝐈𝐃𝐬</b>")
    USER_STATE[call.from_user.id] = {"step": "vc_link"}
    bot.send_message(call.message.chat.id, "🔗 <b>𝐕𝐂 𝐋𝐈𝐍𝐊:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "vc_link")
def handle_vc_link(message):
    uid = message.from_user.id
    USER_STATE[uid] = {"step": "vc_count", "link": message.text.strip()}
    avail = len(get_all_sessions())
    bot.reply_to(message, f"🔢 <b>𝐂𝐎𝐔𝐍𝐓 ({avail}):</b>")

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "vc_count")
def handle_vc_count(message):
    state = USER_STATE.pop(message.from_user.id)
    sessions = get_all_sessions()
    count = int(message.text.strip()) if message.text.strip().isdigit() else len(sessions)
    count = max(1, min(count, len(sessions)))
    target_sessions = sessions[:count]
    parsed = parse_tg_link(state["link"])

    STOP_FLAGS["vc"] = False
    status = bot.send_message(message.chat.id, f"⏳ <b>0/{count}</b>", reply_markup=stop_markup("vc"))

    def _run_vc():
        async def _work():
            VC_LAST_ERRORS.clear()
            ok, hand_ok, fail = 0, 0, 0
            for idx, (phone, s_str) in enumerate(target_sessions, start=1):
                if STOP_FLAGS.get("vc"):
                    break
                tc = TelegramClient(StringSession(s_str), API_ID, API_HASH)
                try:
                    await tc.connect()
                    if not await tc.is_user_authorized():
                        fail += 1
                        VC_LAST_ERRORS.append(f"{phone}: unauthorized")
                        await tc.disconnect()
                        continue
                    entity = await resolve_vc_entity(tc, parsed)
                    call_obj = await get_group_call_obj(tc, parsed)
                    me_peer = await tc.get_input_entity("me")
                    await join_vc_with_engine(tc, phone, entity, call_obj, me_peer)
                    entry = {"client": tc, "call": call_obj, "peer": me_peer, "phone": phone}
                    ACTIVE_VC_SESSIONS.append(entry)
                    ok += 1
                    if await raise_hand_for_session(entry):
                        hand_ok += 1
                except Exception as exc:
                    fail += 1
                    VC_LAST_ERRORS.append(f"{phone}: {exc}")
                    try:
                        await tc.disconnect()
                    except Exception:
                        pass
                if idx % 2 == 0 or idx == count:
                    try:
                        bot.edit_message_text(
                            f"⏳ <b>{idx}/{count}</b>\n✅ <code>{ok}</code> | ✋ <code>{hand_ok}</code> | ❌ <code>{fail}</code>",
                            message.chat.id, status.message_id, reply_markup=stop_markup("vc")
                        )
                    except Exception:
                        pass
                if idx < count and not STOP_FLAGS.get("vc"):
                    await asyncio.sleep(VC_JOIN_DELAY_SEC)
            if ACTIVE_VC_SESSIONS:
                ensure_vc_loop()
            return ok, hand_ok, fail

        ok, hand_ok, fail = run_async(_work()).result(timeout=600)
        err_note = ""
        if fail and VC_LAST_ERRORS:
            err_note = "\n⚠️ <code>" + VC_LAST_ERRORS[0][:120] + "</code>"
        bot.edit_message_text(
            f"🎙️ <b>𝐕𝐂:</b> ✅ <code>{ok}</code> | ✋ <code>{hand_ok}</code> | ❌ <code>{fail}</code>{err_note}",
            message.chat.id, status.message_id, reply_markup=stop_markup("vc")
        )

    threading.Thread(target=_run_vc, daemon=True).start()

@bot.callback_query_handler(func=lambda c: c.data == "act_hand_up")
def cb_hand_up(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔", show_alert=True)
    async def _raise_all():
        ok = 0
        for entry in list(ACTIVE_VC_SESSIONS):
            if await raise_hand_for_session(entry):
                ok += 1
        return ok
    ok = run_async(_raise_all()).result(timeout=60)
    bot.answer_callback_query(call.id, f"✋ {ok}", show_alert=True)

# ==========================================================
#   𝐒𝐓𝐎𝐏 & 𝐏𝐋𝐀𝐍
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "my_plan")
def cb_my_plan(call):
    uid = call.from_user.id
    if is_owner(uid):
        return bot.answer_callback_query(call.id, "👑 Unlimited", show_alert=True)
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT expiry_ts FROM users WHERE user_id=?", (uid,))
    row = c.fetchone()
    conn.close()
    if not row or row[0] <= time.time():
        return bot.answer_callback_query(call.id, "⚠️ 0", show_alert=True)
    left_sec = int(row[0] - time.time())
    hrs, rem = divmod(left_sec, 3600)
    mins = rem // 60
    bot.answer_callback_query(call.id, f"⏳ {hrs}h {mins}m", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data.startswith("act_stop_"))
def cb_stop(call):
    target = call.data.replace("act_stop_", "")
    if target == "all":
        for k in STOP_FLAGS:
            STOP_FLAGS[k] = True
        async def _leave_all_vc():
            for entry in list(ACTIVE_VC_SESSIONS):
                try:
                    await entry["client"].disconnect()
                except Exception:
                    pass
            ACTIVE_VC_SESSIONS.clear()
        run_async(_leave_all_vc())
    else:
        STOP_FLAGS[target] = True
        if target == "vc":
            async def _leave_vc():
                for entry in list(ACTIVE_VC_SESSIONS):
                    try:
                        await entry["client"].disconnect()
                    except Exception:
                        pass
                ACTIVE_VC_SESSIONS.clear()
            run_async(_leave_vc())
    bot.answer_callback_query(call.id, "🛑", show_alert=True)

if __name__ == "__main__":
    threading.Thread(target=expiry_watcher, daemon=True).start()
    print("𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓 𝐢𝐬 𝐫𝐮𝐧𝐧𝐢𝐧𝐠...")
    bot.infinity_polling(skip_pending=True)
