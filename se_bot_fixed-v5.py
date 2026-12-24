import os
import json
import time
import sqlite3
import asyncio
import threading
from collections import deque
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
    GetPollResultsRequest,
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
#   𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓  —  𝐂𝐎𝐍𝐅𝐈𝐆 (यहाँ अपनी ID डालें)
# ==========================================================
BOT_TOKEN = "9255980479:AAGEbN6tTM-WALKanxl4Xpvh4MZ8VrP3vBw"

# दोनों Owners के Usernames (हटाए नहीं गए हैं)
OWNER_1_USERNAME = "@VVIPSHIVAM0099"
OWNER_2_USERNAME = "@SULTANxBHAI"

# Owner के numeric Telegram User IDs (कमांड/पैनल एक्सेस के लिए)
OWNER_IDS = [8959877587, 8923985884]

# Telethon Userbot credentials
API_ID = 32947209
API_HASH = "e2015a5e5bbdaa2845df967791da2d45"
DB_FILE = "m2m_bot.db"
SESSIONS_DIR = "sessions"
START_TIME = time.time()

# ==========================================================
#   24/7 𝐊𝐄𝐄𝐏 𝐀𝐋𝐈𝐕𝐄 𝐒𝐄𝐑𝐕𝐄𝐑
# ==========================================================
app_web = Flask(__name__)

@app_web.route("/")
def home():
    return "𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓 𝐈𝐒 𝐎𝗡𝗟𝗜𝗡𝗘 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app_web.run(host="0.0.0.0", port=port, use_reloader=False)

threading.Thread(target=run_web, daemon=True).start()

# ==========================================================
#   𝐏𝐋𝐀𝐍𝐒 𝐂𝐎𝐍𝐅𝐈𝐆 (पैसे और समय)
# ==========================================================
PLANS = {
    "3h":  {"label": "⚡ 𝟑 𝐇𝐑𝐒 - 𝟑𝟗 𝐑𝐒 (𝐓𝐑𝐔𝐒𝐓)", "price": 39,  "seconds": 3 * 3600},
    "1d":  {"label": "🔥 𝟏 𝐃𝐀𝐘 - 𝟗𝟗 𝐑𝐒",          "price": 99,  "seconds": 1 * 86400},
    "10d": {"label": "💎 𝟏𝟎 𝐃𝐀𝐘𝐒 - 𝟑𝟗𝟗 𝐑𝐒",       "price": 399, "seconds": 10 * 86400},
    "30d": {"label": "👑 𝟑𝟎 𝐃𝐀𝐘𝐒 - 𝟕𝟗𝟗 𝐑𝐒",       "price": 799, "seconds": 30 * 86400},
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
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('owner_1', ?)", (OWNER_1_USERNAME,))
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('owner_2', ?)", (OWNER_2_USERNAME,))
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('active_contact', ?)", (OWNER_1_USERNAME,))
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
    conn.commit()
    conn.close()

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

# Async loop for Telethon in background thread
BG_LOOP = asyncio.new_event_loop()
def start_bg_loop(loop):
    asyncio.set_event_loop(loop)
    loop.run_forever()
threading.Thread(target=start_bg_loop, args=(BG_LOOP,), daemon=True).start()

def run_async(coro):
    return asyncio.run_coroutine_threadsafe(coro, BG_LOOP)

# Stop flags & states
STOP_FLAGS = {
    "m2m": False,
    "reaction": False,
    "vc": False,
}
USER_STATE = {}
TEMP_CLIENTS = {}
ACTIVE_VC_SESSIONS = []  # [{"client": tc, "call": call_obj, "peer": me_peer}]
VC_LOOP_STARTED = False

# ==========================================================
#   𝐓𝐄𝐋𝐄𝐓𝐇𝐎𝐍 𝐇𝐄𝐋𝐏𝐄𝐑𝐒 (𝐋𝐄𝐀𝐕𝐄 & 𝐑𝐄𝐉𝐎𝐈𝐍 + 𝐕𝐂 + 𝐇𝐀𝐍𝐃 𝐔𝐏)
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
    """Agar channel/group pehle se join hai to leave karke dobara join / request bheje"""
    kind, target, _ = parsed
    try:
        if kind == "invite":
            # Try importing first; if already participant, leave and re-import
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

async def get_group_call_obj(tc: TelegramClient, parsed):
    kind, target, _ = parsed
    if kind == "invite":
        try:
            await tc(ImportChatInviteRequest(hash=target))
        except (InviteRequestSentError, UserAlreadyParticipantError):
            pass
        dialogs = await tc.get_dialogs(limit=25)
        entity = None
        for d in dialogs:
            if d.is_channel or d.is_group:
                entity = d.entity
                break
        if entity is None:
            raise ValueError("Invite chat entity not found")
    else:
        try:
            await tc(JoinChannelRequest(channel=target))
        except (InviteRequestSentError, UserAlreadyParticipantError):
            pass
        try:
            entity = await tc.get_entity(target)
        except Exception:
            await tc.get_dialogs(limit=30)
            entity = await tc.get_entity(target)

    if isinstance(entity, PeerChannel) or getattr(entity, "megagroup", False) or getattr(entity, "broadcast", False):
        full = await tc(GetFullChannelRequest(channel=entity))
        call = getattr(full.full_chat, "call", None)
    else:
        chat_id = getattr(entity, "id", entity)
        full = await tc(GetFullChatRequest(chat_id=chat_id))
        call = getattr(full.full_chat, "call", None)

    if not call:
        raise RuntimeError("Active VC not found in chat")
    return InputGroupCall(id=call.id, access_hash=call.access_hash)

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
        await asyncio.sleep(6)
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
                await tc(EditGroupCallParticipantRequest(
                    call=call_obj,
                    participant=me_peer,
                    raise_hand=True,
                    muted=False,
                ))
            except Exception:
                try:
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
#   𝐊𝐄𝐘𝐁𝐎𝐀𝐑𝐃𝐒 (मोटे-मोटे अक्षरों में)
# ==========================================================
def no_access_markup():
    m = types.InlineKeyboardMarkup(row_width=1)
    m.add(types.InlineKeyboardButton("➕ 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", callback_data="add_acc"))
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
        types.InlineKeyboardButton("📢 𝐂𝐡𝐚𝐧𝐧𝐞𝐥 𝐉𝐨𝐢𝐧 / 𝐌𝟐𝐌", callback_data="act_m2m"),
        types.InlineKeyboardButton("❤️ 𝐌𝐮𝐥𝐭𝐢 𝐑𝐞𝐚𝐜𝐭𝐢𝐨𝐧", callback_data="act_reaction"),
    )
    m.add(
        types.InlineKeyboardButton("🎙️ 𝐕𝐂 𝐉𝐨𝐢𝐧 + 𝐇𝐚𝐧𝐝 𝐔𝐩", callback_data="act_vc"),
        types.InlineKeyboardButton("📅 𝐒𝐜𝐡𝐞𝐝𝐮𝐥𝐞 𝐕𝐂 + 𝐇𝐚𝐧𝐝 𝐔𝐩", callback_data="act_vc_schedule"),
    )
    m.add(
        types.InlineKeyboardButton("🛑 𝐒𝐓𝐎𝐏 𝐀𝐋𝐋 / 𝐑𝐄𝐀𝐂𝐓𝐈𝐎𝐍 / 𝐕𝐂", callback_data="act_stop_all")
    )
    m.add(
        types.InlineKeyboardButton("⏳ 𝐌𝐲 𝐏𝐥𝐚𝐧 𝐒𝐭𝐚𝐭𝐮𝐬", callback_data="my_plan"),
        types.InlineKeyboardButton("📋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 𝐋𝐈𝐒𝐓", callback_data="acc_list"),
    )
    # केवल Owner को दिखने वाले Extra Buttons
    if is_owner(user_id):
        m.add(
            types.InlineKeyboardButton("📸 𝐁𝐫𝐨𝐚𝐝𝐜𝐚𝐬𝐭 (𝐏𝐡𝐨𝐭𝐨+𝐓𝐞𝐱𝐭)", callback_data="own_broadcast"),
            types.InlineKeyboardButton("💳 𝐒𝐞𝐭 𝐐𝐑 𝐂𝐨𝐝𝐞", callback_data="own_set_qr"),
        )
        m.add(
            types.InlineKeyboardButton("👑 𝐒𝐰𝐢𝐭𝐜𝐡 𝐎𝐰𝐧𝐞𝐫 𝐂𝐨𝐧𝐭𝐚𝐜𝐭", callback_data="own_switch_owner"),
            types.InlineKeyboardButton("👥 𝐀𝐜𝐭𝐢𝐯𝐞 𝐔𝐬𝐞𝐫𝐬", callback_data="own_users"),
        )
        m.add(
            types.InlineKeyboardButton("➕ 𝐆𝐢𝐯𝐞 𝐀𝐜𝐜𝐞𝐬𝐬", callback_data="own_grant"),
            types.InlineKeyboardButton("🗑️ 𝐑𝐞𝐦𝐨𝐯𝐞 𝐀𝐜𝐜𝐞𝐬𝐬", callback_data="own_revoke"),
        )
        m.add(
            types.InlineKeyboardButton("💾 𝐁𝐚𝐜𝐤𝐮𝐩 𝐃𝐁", callback_data="own_backup_db"),
            types.InlineKeyboardButton("🧹 𝐂𝐥𝐞𝐚𝐫 𝐃𝐞𝐚𝐝 𝐈𝐃𝐬", callback_data="own_remove_dead"),
        )
    return m

def stop_markup(target="all"):
    m = types.InlineKeyboardMarkup()
    m.add(types.InlineKeyboardButton("🛑 𝐒𝐓𝐎𝐏", callback_data=f"act_stop_{target}"))
    return m

# ==========================================================
#   𝐀𝐔𝐓𝐎-𝐄𝐗𝐏𝐈𝐑𝐘 𝐂𝐇𝐄𝐂𝐊𝐄𝐑 (3H / 1D / 10D / 30D)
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
                        f"<b>आपका 𝐀𝐜𝐜𝐞𝐬𝐬 अपने-आप हटा दिया गया है। दोबारा 𝐀𝐜𝐜𝐞𝐬𝐬 लेने के लिए नीचे से नया प्लान चुनें या 𝐎𝐰𝐧𝐞𝐫 को 𝐃𝐌 करें।</b>",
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
#   /𝐬𝐭𝐚𝐫𝐭 𝐂𝐎𝐌𝐌𝐀𝐍𝐃
# ==========================================================
@bot.message_handler(commands=["start"])
def cmd_start(message):
    register_user(message.from_user)
    uid = message.from_user.id
    uname = message.from_user.first_name or "User"
    username = f"@{message.from_user.username}" if message.from_user.username else "No Username"
    o1 = get_setting("owner_1", OWNER_1_USERNAME)
    o2 = get_setting("owner_2", OWNER_2_USERNAME)

    if not is_owner(uid):
        acc_status = "✅ APPROVED" if has_access(uid) else "⛔ NO ACCESS"
        notify_owners(
            f"🔔 <b>नया यूज़र बोट स्टार्ट किया!</b>\n"
            f"👤 <b>𝐍𝐚𝐦𝐞:</b> {uname} ({username})\n"
            f"🆔 <b>𝐈𝐃:</b> <code>{uid}</code>\n"
            f"🛡️ <b>𝐒𝐭𝐚𝐭𝐮𝐬:</b> {acc_status}"
        )

    header = (
        f"🔥 <b>𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓</b> 🔥\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"👑 <b>𝐎𝐰𝐧𝐞𝐫 𝟏:</b> {o1}\n"
        f"👑 <b>𝐎𝐰𝐧𝐞𝐫 𝟐:</b> {o2}\n"
        f"💀 <b>𝐓𝐨𝐭𝐚𝐥 𝐈𝐃𝐬:</b> <code>{len(get_all_sessions())}</code> | 🎙️ <b>𝐕𝐂 𝐀𝐜𝐭𝐢𝐯𝐞:</b> <code>{len(ACTIVE_VC_SESSIONS)}</code>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
    )

    if not has_access(uid):
        bot.send_message(
            message.chat.id,
            header +
            "⛔ <b>आपके पास 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!</b>\n\n"
            "<b>𝐀𝐜𝐜𝐞𝐬𝐬 लेने के लिए नीचे दिए गए प्लान चुनें (𝟑 घंटे का ट्रस्ट प्लान भी उपलब्ध है) "
            "या ➕ 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 दबाएँ या सीधे 𝐎𝐰𝐧𝐞𝐫 से संपर्क करें:</b>",
            reply_markup=no_access_markup()
        )
        return

    bot.send_message(
        message.chat.id,
        header + "✅ <b>𝐀𝐜𝐜𝐞𝐬𝐬 𝐀𝐜𝐭𝐢𝐯𝐞!</b> <b>नीचे से अपना काम चुनें:</b>",
        reply_markup=main_menu_markup(uid)
    )

# ==========================================================
#   𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 (𝐏𝐇𝐎𝐍𝐄 -> 𝐎𝐓𝐏 -> 𝟐𝐅𝐀 -> 𝐒𝐀𝐕𝐄 & 𝐋𝐎𝐂𝐊)
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "add_acc")
def cb_add_acc(call):
    uid = call.from_user.id
    USER_STATE[uid] = {"step": "ask_phone"}
    bot.send_message(call.message.chat.id, "📱 <b>𝐒𝐄𝐍𝐃 𝐍𝐔𝗠𝗕𝗘𝗥 (जैसे: +919876543210):</b>")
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
        fut = run_async(_send_code())
        fut.result(timeout=30)
        USER_STATE[uid] = {"step": "ask_otp"}
        bot.reply_to(message, "📩 <b>𝐒𝐄𝐍𝐃 𝐎𝐓𝐏</b>")
    except Exception as e:
        USER_STATE.pop(uid, None)
        bot.reply_to(message, f"❌ <b>𝐎𝐓𝐏 𝐒𝐄𝐍𝐃 𝐅𝐀𝐈𝐋𝐄𝐃:</b> <code>{e}</code>")

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "ask_otp")
def handle_ask_otp(message):
    uid = message.from_user.id
    otp = message.text.strip().replace(" ", "").replace("-", "")
    info = TEMP_CLIENTS.get(uid)
    if not info:
        USER_STATE.pop(uid, None)
        bot.reply_to(message, "❌ <b>𝐒𝐄𝐒𝐒𝐈𝐎𝐍 𝐄𝐗𝐏𝐈𝗥𝐄𝗗! दोबारा 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 दबाएँ।</b>")
        return

    async def _sign_in():
        tc = info["client"]
        await tc.sign_in(phone=info["phone"], code=otp, phone_code_hash=info["phone_code_hash"])
        s_str = tc.session.save()
        await tc.disconnect()
        return s_str

    try:
        fut = run_async(_sign_in())
        s_str = fut.result(timeout=30)
        phone = info["phone"]
        save_session(phone, s_str, uid)
        inc_user_stat(uid, "ids_added", 1)
        TEMP_CLIENTS.pop(uid, None)
        USER_STATE.pop(uid, None)
        notify_owners(
            f"➕ <b>नया अकाउंट ऐड हुआ!</b>\n"
            f"👤 <b>𝐔𝐬𝐞𝐫:</b> <code>{uid}</code> ({message.from_user.first_name or 'User'})\n"
            f"📱 <b>𝐍𝐮𝐦𝐛𝐞𝐫:</b> <code>{phone}</code>\n"
            f"💀 <b>𝐓𝐨𝐭𝐚𝐥 𝐈𝐃𝐬:</b> <code>{len(get_all_sessions())}</code>"
        )
        bot.reply_to(
            message,
            f"✅ <b>अकाउंट <code>{phone}</code> सफलतापूर्वक सेव हो गया!</b>",
            reply_markup=main_menu_markup(uid) if has_access(uid) else no_access_markup()
        )
    except SessionPasswordNeededError:
        USER_STATE[uid] = {"step": "ask_2fa"}
        bot.reply_to(message, "🔐 <b>𝟐-𝐒𝐓𝐄𝐏 𝐕𝐄𝐑𝐈𝐅𝐈𝐂𝐀𝐓𝐈𝐎𝐍 (𝐏𝐀𝐒𝐒𝐖𝐎𝐑𝐃) 𝐄𝗡𝗧𝗘𝗥 करें:</b>")
    except Exception as e:
        TEMP_CLIENTS.pop(uid, None)
        USER_STATE.pop(uid, None)
        bot.reply_to(message, f"❌ <b>𝐋𝐎𝐆𝐈𝐍 𝐅𝐀𝐈𝐋𝐄𝐃:</b> <code>{e}</code>")

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "ask_2fa")
def handle_ask_2fa(message):
    uid = message.from_user.id
    pwd = message.text.strip()
    info = TEMP_CLIENTS.get(uid)
    if not info:
        USER_STATE.pop(uid, None)
        bot.reply_to(message, "❌ <b>𝐒𝐄𝐒𝐒𝐈𝐎𝐍 𝐄𝐗𝐏𝐈𝗥𝐄𝗗!</b>")
        return

    async def _sign_in_2fa():
        tc = info["client"]
        await tc.sign_in(password=pwd)
        s_str = tc.session.save()
        await tc.disconnect()
        return s_str

    try:
        fut = run_async(_sign_in_2fa())
        s_str = fut.result(timeout=30)
        phone = info["phone"]
        save_session(phone, s_str, uid)
        inc_user_stat(uid, "ids_added", 1)
        TEMP_CLIENTS.pop(uid, None)
        USER_STATE.pop(uid, None)
        notify_owners(
            f"➕ <b>नया अकाउंट ऐड हुआ (𝟐𝐅𝐀)!</b>\n"
            f"👤 <b>𝐔𝐬𝐞𝐫:</b> <code>{uid}</code> ({message.from_user.first_name or 'User'})\n"
            f"📱 <b>𝐍𝐮𝐦𝐛𝐞𝐫:</b> <code>{phone}</code>\n"
            f"💀 <b>𝐓𝐨𝐭𝐚𝐥 𝐈𝐃𝐬:</b> <code>{len(get_all_sessions())}</code>"
        )
        bot.reply_to(
            message,
            f"✅ <b>अकाउंट <code>{phone}</code> सफलतापूर्वक सेव हो गया!</b>",
            reply_markup=main_menu_markup(uid) if has_access(uid) else no_access_markup()
        )
    except Exception as e:
        TEMP_CLIENTS.pop(uid, None)
        USER_STATE.pop(uid, None)
        bot.reply_to(message, f"❌ <b>𝟐𝐅𝐀 𝐅𝐀𝐈𝐋𝐄𝐃:</b> <code>{e}</code>")

@bot.callback_query_handler(func=lambda c: c.data == "acc_list")
def cb_acc_list(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔ Access नहीं है!", show_alert=True)
    sessions = get_all_sessions()
    if not sessions:
        return bot.send_message(call.message.chat.id, "📭 <b>कोई अकाउंट ऐड नहीं है!</b>")
    lines = "\n".join([f"🔹 <code>{p}</code> — <b>𝐀𝐂𝐓𝐈𝐕𝗘 & 𝐋𝐎𝐂𝐊𝐄𝐃 🔒</b>" for p, _ in sessions])
    bot.send_message(call.message.chat.id, f"📋 <b>𝐒𝐀𝐕𝐄𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 ({len(sessions)}):</b>\n\n{lines}")
    bot.answer_callback_query(call.id)

# ==========================================================
#   𝐏𝐀𝐘𝐌𝐄𝐍𝐓 & 𝐐𝐑 𝐂𝐎𝐃𝐄 𝐅𝐋𝐎𝐖 (बड़े नोटिस के साथ)
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data.startswith("buy_"))
def cb_buy_plan(call):
    plan_key = call.data.replace("buy_", "")
    plan = PLANS.get(plan_key)
    if not plan:
        return
    uid = call.from_user.id
    USER_STATE[uid] = {"step": "wait_payment_proof", "plan_key": plan_key}
    qr_file_id = get_setting("qr_file_id", "")

    caption = (
        f"💳 <b>{plan['label']}</b>\n"
        f"<b>𝐀𝐦𝐨𝐮𝐧𝐭:</b> <b>₹{plan['price']}</b>\n\n"
        "<b>𝟏️⃣ ऊपर दिए गए 𝐐𝐑 पर पेमेंट करें।</b>\n"
        "<b>𝟐️⃣ पेमेंट होने के बाद 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 (𝐏𝐡𝐨𝐭𝐨) भेजें और 𝐜𝐚𝐩𝐭𝐢𝐨𝐧 में 𝐔𝐓𝐑 𝐍𝐮𝐦𝐛𝐞𝐫 लिखें (या फोटो के बाद 𝐔𝐓𝐑 भेजें)।</b>\n"
        "<b>𝟑️⃣ 𝐎𝐰𝐧𝐞𝐫 𝐂𝐨𝐧𝐟𝐢𝐫𝐦 करते ही आपको तुरंत 𝐀𝐜𝐜𝐞𝐬𝐬 मिल जाएगा!</b>"
    )
    if qr_file_id:
        bot.send_photo(call.message.chat.id, qr_file_id, caption=caption)
    else:
        bot.send_message(
            call.message.chat.id,
            caption + "\n\n⚠️ <b><i>(𝐎𝐰𝐧𝐞𝐫 ने अभी 𝐐𝐑 कोड सेट नहीं किया है — कृपया 𝐎𝐰𝐧𝐞𝐫 से संपर्क करें।)</i></b>",
            reply_markup=no_access_markup()
        )
    bot.answer_callback_query(call.id)

@bot.message_handler(content_types=["photo"])
def handle_photos(message):
    uid = message.from_user.id
    state = USER_STATE.get(uid, {})

    if is_owner(uid) and state.get("step") == "set_qr":
        file_id = message.photo[-1].file_id
        set_setting("qr_file_id", file_id)
        USER_STATE.pop(uid, None)
        bot.reply_to(message, "✅ <b>𝐐𝐑 𝐂𝐨𝐝𝐞 सफलतापूर्वक सेव हो गया है!</b>")
        return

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
        if utr:
            submit_payment_to_owners(uid, plan_key, photo_id, utr, message.chat.id)
            USER_STATE.pop(uid, None)
        else:
            USER_STATE[uid] = {"step": "wait_utr", "plan_key": plan_key, "photo_id": photo_id}
            bot.reply_to(message, "✅ <b>फोटो मिल गई! अब अपना 𝐔𝐓𝐑 𝐍𝐮𝐦𝐛𝐞𝐫 टाइप करके भेजें:</b>")
        return

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "wait_utr")
def handle_utr_text(message):
    uid = message.from_user.id
    state = USER_STATE.pop(uid)
    utr = message.text.strip()
    submit_payment_to_owners(uid, state["plan_key"], state["photo_id"], utr, message.chat.id)

def submit_payment_to_owners(user_id, plan_key, photo_id, utr, user_chat_id):
    plan = PLANS[plan_key]
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO payments (user_id, plan_key, utr, photo_file_id) VALUES (?, ?, ?, ?)",
              (user_id, plan_key, utr, photo_id))
    pay_id = c.lastrowid
    conn.commit()
    conn.close()

    bot.send_message(user_chat_id, "⏳ <b>आपका पेमेंट प्रूफ 𝐎𝐰𝐧𝐞𝐫 को भेज दिया गया है। 𝐂𝐨𝐧𝐟𝐢𝐫𝐦 होते ही आपको बड़ा नोटिस और 𝐀𝐜𝐜𝐞𝐬𝐬 मिल जाएगा!</b>")

    m = types.InlineKeyboardMarkup()
    m.row(
        types.InlineKeyboardButton("✅ 𝐀𝐩𝐩𝐫𝐨𝐯𝐞", callback_data=f"pay_ok_{pay_id}"),
        types.InlineKeyboardButton("❌ 𝐑𝐞𝐣𝐞𝐜𝐭", callback_data=f"pay_no_{pay_id}"),
    )
    info = (
        f"💰 <b>नया पेमेंट 𝐑𝐞𝐪𝐮𝐞𝐬𝐭 (#{pay_id})</b>\n"
        f"<b>𝐔𝐬𝐞𝐫 𝐈𝐃:</b> <code>{user_id}</code>\n"
        f"<b>𝐏𝐥𝐚𝐧:</b> <b>{plan['label']}</b>\n"
        f"<b>𝐔𝐓𝐑:</b> <code>{utr}</code>"
    )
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
        bot.answer_callback_query(call.id, "𝐀𝐥𝐫𝐞𝐚𝐝𝐲 𝐩𝐫𝐨𝐜𝐞𝐬𝐬𝐞𝐝!")
        return

    new_status = "approved" if approve else "rejected"
    c.execute("UPDATE payments SET status=? WHERE id=?", (new_status, pay_id))
    conn.commit()
    conn.close()

    if approve:
        plan = PLANS[plan_key]
        grant_access(uid, plan_key, plan["seconds"])
        bot.send_message(
            uid,
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🎉 <b>बड़ा नोटिस: 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐒𝐔𝐂𝐂𝐄𝐒𝐒𝐅𝐔𝐋!</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"✅ <b>आपका पेमेंट अप्रूव हो गया है!</b>\n"
            f"💎 <b>𝐏𝐥𝐚𝐧:</b> {plan['label']}\n"
            f"🚀 <b>अब आप 𝐀𝐜𝐜𝐞𝐬𝐬 का पूरा इस्तेमाल कर सकते हैं!</b>",
            reply_markup=main_menu_markup(uid)
        )
        bot.answer_callback_query(call.id, "✅ 𝐀𝐩𝐩𝐫𝐨𝐯𝐞𝐝 & 𝐀𝐜𝐜𝐞𝐬𝐬 𝐆𝐫𝐚𝐧𝐭𝐞𝐝!")
    else:
        bot.send_message(
            uid,
            "━━━━━━━━━━━━━━━━━━━━\n"
            "❌ <b>बड़ा नोटिस: 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐅𝐀𝐈𝐋𝐄𝐃 / 𝐑𝐄𝐉𝐄𝐂𝐓𝐄𝐃!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "<b>आपका पेमेंट प्रूफ 𝐑𝐞𝐣𝐞𝐜𝐭 कर दिया गया है। सही 𝐔𝐓𝐑/फोटो के साथ दोबारा ट्राई करें या 𝐎𝐰𝐧𝐞𝐫 को 𝐃𝐌 करें।</b>",
            reply_markup=no_access_markup()
        )
        bot.answer_callback_query(call.id, "❌ 𝐑𝐞𝐣𝐞𝐜𝐭𝐞𝐝")

# ==========================================================
#   𝐎𝐖𝐍𝐄𝐑 𝐆𝐑𝐀𝐍𝐓 / 𝐑𝐄𝐕𝐎𝐊𝐄 𝐀𝐂𝐂𝐄𝗦𝗦 + 𝐓𝐎𝐎𝐋𝐒
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "own_grant")
def cb_own_grant(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "grant_uid"}
    bot.send_message(call.message.chat.id, "🆔 <b>जिस यूज़र को 𝐀𝐜𝐜𝐞𝐬𝐬 देना है, उसकी numeric 𝐔𝐬𝐞𝐫 𝐈𝐃 भेजें:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and is_owner(m.from_user.id) and USER_STATE.get(m.from_user.id, {}).get("step") == "grant_uid")
def handle_grant_uid(message):
    if not message.text.strip().isdigit():
        return bot.reply_to(message, "❌ <b>सिर्फ नंबर 𝐔𝐬𝐞𝐫 𝐈𝐃 भेजें!</b>")
    target = int(message.text.strip())
    USER_STATE.pop(message.from_user.id, None)
    grant_access(target, "30d", PLANS["30d"]["seconds"])
    bot.reply_to(message, f"✅ <b>यूज़र <code>{target}</code> को 𝟑𝟎 दिन का 𝐀𝐜𝐜𝐞𝐬𝐬 मिल गया!</b>")
    try:
        bot.send_message(
            target,
            "━━━━━━━━━━━━━━━━━━━━\n"
            "🔔 <b>बड़ा नोटिस: 𝐀𝐂𝐂𝐄𝐒𝐒 𝐆𝐑𝐀𝐍𝐓𝐄𝐃!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "🎉 <b>आपको 𝐎𝐰𝐧𝐞𝐫 की तरफ से 𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓 का 𝐀𝐜𝐜𝐞𝐬𝐬 मिल चुका है! `/start` दबाएँ!</b>",
            reply_markup=main_menu_markup(target)
        )
    except Exception:
        pass

@bot.callback_query_handler(func=lambda c: c.data == "own_revoke")
def cb_own_revoke(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "revoke_uid"}
    bot.send_message(call.message.chat.id, "🗑️ <b>जिस यूज़र का 𝐀𝐜𝐜𝐞𝐬𝐬 हटाना है, उसकी 𝐔𝐬𝐞𝐫 𝐈𝐃 भेजें:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and is_owner(m.from_user.id) and USER_STATE.get(m.from_user.id, {}).get("step") == "revoke_uid")
def handle_revoke_uid(message):
    if not message.text.strip().isdigit():
        return bot.reply_to(message, "❌ <b>सिर्फ नंबर 𝐔𝐬𝐞𝐫 𝐈𝐃 भेजें!</b>")
    target = int(message.text.strip())
    if is_owner(target):
        return bot.reply_to(message, "❌ <b>𝐎𝐰𝐧𝐞𝐫 का 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं हटा सकते!</b>")
    USER_STATE.pop(message.from_user.id, None)
    revoke_access(target)
    bot.reply_to(message, f"🗑️ <b>यूज़र <code>{target}</code> का 𝐀𝐜𝐜𝐞𝐬𝐬 हटा दिया गया!</b>")
    try:
        bot.send_message(target, "⛔ <b>बड़ा नोटिस: आपका 𝐀𝐜𝐜𝐞𝐬𝐬 𝐎𝐰𝐧𝐞𝐫 द्वारा हटा दिया गया है!</b>", reply_markup=no_access_markup())
    except Exception:
        pass

@bot.callback_query_handler(func=lambda c: c.data == "own_broadcast")
def cb_owner_broadcast(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "broadcast"}
    bot.send_message(
        call.message.chat.id,
        "📸 <b>𝐁𝐫𝐨𝐚𝐝𝐜𝐚𝐬𝐭 भेजें:</b>\n"
        "<b>अब एक 𝐏𝐡𝐨𝐭𝐨 (𝐜𝐚𝐩𝐭𝐢𝐨𝐧 के साथ) या सिर्फ 𝐓𝐞𝐱𝐭 𝐌𝐞𝐬𝐬𝐚𝐠𝐞 भेजें। "
        "हर यूज़र के पास नीचे ✅ देख लिया बटन जाएगा और आपको गिनती मिलेगी!</b>"
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and is_owner(m.from_user.id) and USER_STATE.get(m.from_user.id, {}).get("step") == "broadcast")
def handle_broadcast_text(message):
    USER_STATE.pop(message.from_user.id, None)
    send_broadcast_to_all(file_id=None, text=message.text, owner_chat_id=message.chat.id)

def send_broadcast_to_all(file_id, text, owner_chat_id):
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
            if file_id:
                bot.send_photo(uid, file_id, caption=f"<b>{text}</b>" if text else "", reply_markup=seen_btn)
            else:
                bot.send_message(uid, f"<b>{text}</b>", reply_markup=seen_btn)
            sent += 1
        except Exception:
            pass
    bot.send_message(owner_chat_id, f"✅ <b>𝐁𝐫𝐨𝐚𝐝𝐜𝐚𝐬𝐭 #{bid} — {sent} यूज़र्स को भेजा गया!</b>")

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

    bot.answer_callback_query(call.id, "✅ आपने देख लिया!")
    if inserted:
        for oid in OWNER_IDS:
            try:
                bot.send_message(oid, f"👁️ <b>𝐁𝐫𝐨𝐚𝐝𝐜𝐚𝐬𝐭 #{bid} — अब तक {total_seen} बंदों ने देख लिया है।</b>")
            except Exception:
                pass

@bot.callback_query_handler(func=lambda c: c.data == "own_set_qr")
def cb_set_qr(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "set_qr"}
    bot.send_message(call.message.chat.id, "💳 <b>अब अपना 𝐏𝐚𝐲𝐭𝐦 / 𝐔𝐏𝐈 𝐐𝐑 𝐂𝐨𝐝𝐞 फोटो भेजें:</b>")
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data == "own_switch_owner")
def cb_switch_owner(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "update_owner_2"}
    o1 = get_setting("owner_1", OWNER_1_USERNAME)
    o2 = get_setting("owner_2", OWNER_2_USERNAME)
    bot.send_message(
        call.message.chat.id,
        f"<b>𝐂𝐮𝐫𝐫𝐞𝐧𝐭 𝐎𝐰𝐧𝐞𝐫 𝟏 (𝐏𝐞𝐫𝐦𝐚𝐧𝐞𝐧𝐭):</b> {o1}\n<b>𝐂𝐮𝐫𝐫𝐞𝐧𝐭 𝐎𝐰𝐧𝐞𝐫 𝟐:</b> {o2}\n\n"
        "<b>𝐎𝐰𝐧𝐞𝐫 𝟐 का नया @𝐮𝐬𝐞𝐫𝐧𝐚𝐦𝐞 भेजें (अगर बदलना हो):</b>"
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and is_owner(m.from_user.id) and USER_STATE.get(m.from_user.id, {}).get("step") == "update_owner_2")
def handle_update_owner2(message):
    new_u = message.text.strip()
    if not new_u.startswith("@"):
        new_u = "@" + new_u
    set_setting("owner_2", new_u)
    USER_STATE.pop(message.from_user.id, None)
    bot.reply_to(message, f"✅ <b>𝐎𝐰𝐧𝐞𝐫 𝟐 अपडेट हो गया: {new_u}</b>")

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
    bot.answer_callback_query(call.id, f"𝐓𝐨𝐭𝐚𝐥: {total} | 𝐀𝐜𝐭𝐢𝐯𝐞 𝐏𝐚𝐢𝐝: {active}", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data == "own_backup_db")
def cb_own_backup(call):
    if not is_owner(call.from_user.id):
        return
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "rb") as f:
            bot.send_document(call.message.chat.id, f, caption=f"💾 <b>𝐃𝐁 𝐁𝐚𝐜𝐤𝐮𝐩 — 𝐓𝐨𝐭𝐚𝐥 𝐈𝐃𝐬: {len(get_all_sessions())}</b>")
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data == "own_remove_dead")
def cb_own_remove_dead(call):
    if not is_owner(call.from_user.id):
        return
    sessions = get_all_sessions()
    if not sessions:
        return bot.answer_callback_query(call.id, "कोई अकाउंट नहीं है!", show_alert=True)
    status = bot.send_message(call.message.chat.id, "🧹 <b>𝐃𝐞𝐚𝐝 𝐈𝐃𝐬 चेक हो रही हैं...</b>")

    async def _clean():
        dead = []
        alive = 0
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
        try:
            alive, removed = run_async(_clean()).result(timeout=120)
            bot.edit_message_text(
                f"🧹 <b>𝐃𝐞𝐚𝐝 𝐈𝐃𝐬 𝐂𝐥𝐞𝐚𝐧𝐮𝐩 𝐃𝐨𝐧𝐞!</b>\n✅ <b>𝐀𝐥𝐢𝐯𝐞:</b> <code>{alive}</code> | ❌ <b>𝐑𝐞𝐦𝐨𝐯𝐞𝐝:</b> <code>{removed}</code>",
                call.message.chat.id, status.message_id
            )
        except Exception as e:
            bot.edit_message_text(f"❌ Error: {e}", call.message.chat.id, status.message_id)

    threading.Thread(target=_run, daemon=True).start()
    bot.answer_callback_query(call.id)

# ==========================================================
#   𝐔𝐒𝐄𝐑 𝐀𝐂𝐓𝐈𝐎𝐍𝐒: 𝐌𝟐𝐌 (𝐋𝐄𝐀𝐕𝐄 & 𝐑𝐄𝐉𝐎𝐈𝐍), 𝐑𝐄𝐀𝐂𝐓𝐈𝐎𝐍, 𝐕𝐂 + 𝐇𝐀𝐍𝐃 𝐔𝐏
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "my_plan")
def cb_my_plan(call):
    uid = call.from_user.id
    if is_owner(uid):
        bot.answer_callback_query(call.id, "👑 आप 𝐎𝐰𝐧𝐞𝐫 हैं — 𝐔𝐧𝐥𝐢𝐦𝐢𝐭𝐞𝐝 𝐀𝐜𝐜𝐞𝐬𝐬!", show_alert=True)
        return
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT plan_key, expiry_ts FROM users WHERE user_id=?", (uid,))
    row = c.fetchone()
    conn.close()
    if not row or row[1] <= time.time():
        bot.answer_callback_query(call.id, "⚠️ कोई 𝐀𝐜𝐭𝐢𝐯𝐞 प्लान नहीं है।", show_alert=True)
        return
    left_sec = int(row[1] - time.time())
    hrs, rem = divmod(left_sec, 3600)
    mins = rem // 60
    bot.answer_callback_query(call.id, f"⏳ बाकी समय: {hrs}𝐡 {mins}𝐦", show_alert=True)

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
    bot.answer_callback_query(call.id, "🛑 रोक दिया गया!", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data == "act_m2m")
def cb_act_m2m(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔ 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!", show_alert=True)
    if not get_all_sessions():
        return bot.send_message(call.message.chat.id, "❌ <b>पहले ➕ 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 से कम से कम 1 आईडी ऐड करें!</b>")
    STOP_FLAGS["m2m"] = False
    USER_STATE[call.from_user.id] = {"step": "m2m_channel"}
    bot.send_message(
        call.message.chat.id,
        "📢 <b>𝐂𝐡𝐚𝐧𝐧𝐞𝐥 𝐉𝐨𝐢𝐧 / 𝐌𝟐𝐌 (𝐋𝐞𝐚𝐯𝐞 & 𝐑𝐞𝐣𝐨𝐢𝐧 𝐄𝐧𝐚𝐛𝐥𝐞𝐝)</b>\n"
        "<b>चैनल का <code>@username</code> या 𝐈𝐧𝐯𝐢𝐭𝐞 𝐋𝐢𝐧𝐤 भेजें।</b>\n"
        "<b><i>(अगर 𝐈𝐃 पहले से 𝐉𝐨𝐢𝐧 है तो बोट पहले 𝐋𝐞𝐚𝐯𝐞 करेगा फिर दोबारा 𝐉𝐨𝐢𝐧 करेगा — जितनी बार चाहो!)</i></b>",
        reply_markup=stop_markup("m2m")
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "m2m_channel")
def handle_m2m_channel(message):
    uid = message.from_user.id
    channel = message.text.strip()
    USER_STATE.pop(uid, None)
    sessions = get_all_sessions()
    if not sessions:
        return bot.reply_to(message, "❌ <b>कोई 𝐈𝐃 ऐड नहीं है!</b>")

    parsed = parse_tg_link(channel)
    status = bot.send_message(
        message.chat.id,
        f"🔄 <b>𝐌𝟐𝐌 𝐒𝐭𝐚𝐫𝐭𝐞𝐝:</b> <b>{channel}</b>\n<b>𝐋𝐞𝐚𝐯𝐞 → 𝐑𝐞𝐣𝐨𝐢𝐧 प्रोसेस चल रहा है ({len(sessions)} 𝐈𝐃𝐬)...</b>",
        reply_markup=stop_markup("m2m")
    )

    def _run_m2m():
        async def _work():
            ok = 0
            fail = 0
            for idx, (phone, s_str) in enumerate(sessions, start=1):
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
                if idx % 2 == 0 or idx == len(sessions):
                    try:
                        bot.edit_message_text(
                            f"⏳ <b>𝐂𝐡𝐚𝐧𝐧𝐞𝐥 𝐉𝐨𝐢𝐧 / 𝐋𝐞𝐚𝐯𝐞-𝐑𝐞𝐣𝐨𝐢𝐧 ({idx}/{len(sessions)})</b>\n"
                            f"✅ <b>𝐏𝐀𝐒𝐒:</b> <code>{ok}</code> | ❌ <b>𝐅𝐀𝐈𝐋:</b> <code>{fail}</code>",
                            message.chat.id, status.message_id, reply_markup=stop_markup("m2m")
                        )
                    except Exception:
                        pass
            return ok, fail

        try:
            ok, fail = run_async(_work()).result(timeout=600)
            inc_user_stat(uid, "requests_sent", ok)
            notify_owners(
                f"🚀 <b>𝐌𝟐𝐌 / 𝐉𝐨𝐢𝐧 𝐑𝐞𝐩𝐨𝐫𝐭</b>\n"
                f"👤 <b>𝐔𝐬𝐞𝐫:</b> <code>{uid}</code>\n"
                f"🔗 <b>𝐋𝐢𝐧𝐤:</b> <code>{channel}</code>\n"
                f"✅ <b>𝐏𝐀𝐒𝐒:</b> <code>{ok}</code> | ❌ <b>𝐅𝐀𝐈𝐋:</b> <code>{fail}</code>"
            )
            bot.edit_message_text(
                f"✅ <b>𝐂𝐡𝐚𝐧𝐧𝐞𝐥 𝐉𝐨𝐢𝐧 / 𝐋𝐞𝐚𝐯𝐞-𝐑𝐞𝐣𝐨𝐢𝐧 𝐂𝐨𝐦𝐩𝐥𝐞𝐭𝐞!</b>\n"
                f"🟢 <b>𝐏𝐀𝐒𝐒:</b> <code>{ok}</code> | 🔴 <b>𝐅𝐀𝐈𝐋:</b> <code>{fail}</code>",
                message.chat.id, status.message_id
            )
        except Exception as e:
            bot.edit_message_text(f"❌ Error: {e}", message.chat.id, status.message_id)

    threading.Thread(target=_run_m2m, daemon=True).start()

@bot.callback_query_handler(func=lambda c: c.data == "act_reaction")
def cb_act_reaction(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔ 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!", show_alert=True)
    if not get_all_sessions():
        return bot.send_message(call.message.chat.id, "❌ <b>पहले ➕ 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 से कम से कम 1 आईडी ऐड करें!</b>")
    STOP_FLAGS["reaction"] = False
    USER_STATE[call.from_user.id] = {"step": "react_link"}
    bot.send_message(
        call.message.chat.id,
        "❤️ <b>𝐌𝐮𝐥𝐭𝐢𝐩𝐥𝐞 𝐑𝐞𝐚𝐜𝐭𝐢𝐨𝐧 𝐌𝐨𝐝𝐞</b>\n<b>पोस्ट लिंक भेजें — रोकने के लिए नीचे 𝐒𝐓𝐎𝐏 बटन दबाएँ:</b>",
        reply_markup=stop_markup("reaction")
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "react_link")
def handle_react_link(message):
    uid = message.from_user.id
    link = message.text.strip()
    USER_STATE.pop(uid, None)
    parsed = parse_tg_link(link)
    if not parsed[2]:
        return bot.reply_to(message, "❌ <b>पोस्ट लिंक में 𝐦𝐬𝐠 𝐢𝐝 नहीं है! (जैसे: https://t.me/channel/123)</b>")
    sessions = get_all_sessions()
    status = bot.send_message(message.chat.id, "⚡ <b>𝐌𝐮𝐥𝐭𝐢 𝐑𝐞𝐚𝐜𝐭𝐢𝐨𝐧 + 𝐕𝐢𝐞𝐰 भेज रहा हूँ...</b>", reply_markup=stop_markup("reaction"))
    multi_emojis = ["🔥", "❤️", "⚡", "👍", "🎉"]

    def _run_react():
        async def _work():
            ok = 0
            fail = 0
            msg_id = parsed[2]
            for _, s_str in sessions:
                if STOP_FLAGS.get("reaction"):
                    break
                tc = TelegramClient(StringSession(s_str), API_ID, API_HASH)
                try:
                    await tc.connect()
                    if not await tc.is_user_authorized():
                        fail += 1
                        continue
                    peer = await resolve_peer_safely(tc, parsed)
                    try:
                        await tc(GetMessagesViewsRequest(peer=peer, id=[msg_id], increment=True))
                    except Exception:
                        pass
                    for em in multi_emojis:
                        if STOP_FLAGS.get("reaction"):
                            break
                        try:
                            await tc(SendReactionRequest(peer=peer, msg_id=msg_id, reaction=[ReactionEmoji(emoticon=em)], big=True))
                            await asyncio.sleep(0.25)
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

        try:
            ok, fail = run_async(_work()).result(timeout=300)
            bot.edit_message_text(
                f"⚡ <b>𝐑𝐞𝐚𝐜𝐭𝐢𝐨𝐧 𝐃𝐨𝐧𝐞!</b>\n✅ <b>𝐏𝐀𝐒𝐒:</b> <code>{ok}</code> | ❌ <b>𝐅𝐀𝐈𝐋:</b> <code>{fail}</code>",
                message.chat.id, status.message_id
            )
        except Exception as e:
            bot.edit_message_text(f"❌ Error: {e}", message.chat.id, status.message_id)

    threading.Thread(target=_run_react, daemon=True).start()

@bot.callback_query_handler(func=lambda c: c.data in ("act_vc", "act_vc_schedule"))
def cb_act_vc(call):
    if not has_access(call.from_user.id):
        return bot.answer_callback_query(call.id, "⛔ 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!", show_alert=True)
    if not get_all_sessions():
        return bot.send_message(call.message.chat.id, "❌ <b>पहले ➕ 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 से कम से कम 1 आईडी ऐड करें!</b>")
    STOP_FLAGS["vc"] = False
    USER_STATE[call.from_user.id] = {"step": "vc_link"}
    mode = "𝐒𝐜𝐡𝐞𝐝𝐮𝐥𝐞 𝐕𝐂 + 𝐇𝐚𝐧𝐝 𝐔𝐩" if call.data == "act_vc_schedule" else "𝐕𝐂 𝐉𝐨𝐢𝐧 + 𝐇𝐚𝐧𝐝 𝐔𝐩"
    bot.send_message(
        call.message.chat.id,
        f"🎙️ <b>{mode}</b>\n"
        "<b>चैनल/ग्रुप का <code>@username</code> या लिंक भेजें।</b>\n"
        "<b><i>(𝟏 𝐈𝐃 होगी तब भी 𝐕𝐂 𝐉𝐨𝐢𝐧 करेगी और 𝐇𝐚𝐧𝐝 𝐔𝐩 करके टिकी रहेगी!)</i></b>",
        reply_markup=stop_markup("vc")
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "vc_link")
def handle_vc_link(message):
    uid = message.from_user.id
    link = message.text.strip()
    USER_STATE.pop(uid, None)
    parsed = parse_tg_link(link)
    sessions = get_all_sessions()
    status = bot.send_message(message.chat.id, f"🎙️ <b>𝐕𝐂 𝐉𝐨𝐢𝐧 + 𝐇𝐚𝐧𝐝 𝐔𝐩 शुरू हो रहा है ({len(sessions)} 𝐈𝐃𝐬)...</b>", reply_markup=stop_markup("vc"))

    def _run_vc():
        async def _work():
            ok = 0
            hand_ok = 0
            fail = 0
            for _, s_str in sessions:
                if STOP_FLAGS.get("vc"):
                    break
                tc = TelegramClient(StringSession(s_str), API_ID, API_HASH)
                try:
                    await tc.connect()
                    if not await tc.is_user_authorized():
                        fail += 1
                        await tc.disconnect()
                        continue
                    call_obj = await get_group_call_obj(tc, parsed)
                    me_peer = await tc.get_input_entity("me")
                    await tc(JoinGroupCallRequest(
                        call=call_obj,
                        join_as=me_peer,
                        params=DataJSON(data="{}"),
                        muted=False,
                        video_stopped=True,
                    ))
                    entry = {"client": tc, "call": call_obj, "peer": me_peer}
                    ACTIVE_VC_SESSIONS.append(entry)
                    ok += 1
                    if await raise_hand_for_session(entry):
                        hand_ok += 1
                except Exception:
                    fail += 1
                    try:
                        await tc.disconnect()
                    except Exception:
                        pass
            if ACTIVE_VC_SESSIONS:
                ensure_vc_loop()
            return ok, hand_ok, fail

        try:
            ok, hand_ok, fail = run_async(_work()).result(timeout=300)
            bot.edit_message_text(
                f"🎙️ <b>𝐕𝐂 𝐉𝐨𝐢𝐧 + 𝐇𝐚𝐧𝐝 𝐔𝐩 𝐑𝐞𝐬𝐮𝐥𝐭:</b>\n"
                f"✅ <b>𝐈𝐍 𝗩𝗖:</b> <code>{ok}</code> | ✋ <b>𝐇𝐀𝐍𝐃 𝐔𝐏:</b> <code>{hand_ok}</code> | ❌ <b>𝐅𝐀𝐈𝐋:</b> <code>{fail}</code>\n"
                f"🔒 <b>𝐒𝐓𝐀𝐓𝐔𝐒: 𝐕𝐂 में टिके रहेंगे & 𝐇𝐚𝐧𝐝 𝐔𝐩 करते रहेंगे!</b>",
                message.chat.id, status.message_id, reply_markup=stop_markup("vc")
            )
        except Exception as e:
            bot.edit_message_text(f"❌ Error: {e}", message.chat.id, status.message_id)

    threading.Thread(target=_run_vc, daemon=True).start()

# ==========================================================
#   𝐒𝐓𝐀𝐑𝐓 𝐁𝐎𝐓
# ==========================================================
if __name__ == "__main__":
    threading.Thread(target=expiry_watcher, daemon=True).start()
    print("𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓 𝐢𝐬 𝐫𝐮𝐧𝐧𝐢𝐧𝐠...")
    bot.infinity_polling(skip_pending=True)
