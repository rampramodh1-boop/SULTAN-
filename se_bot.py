import os
import time
import sqlite3
import threading
import asyncio
import telebot
from telebot import types

# ==========================================================
#   𝐒𝐔𝐋𝐓𝐀𝐍 𝐗 𝐒𝐇𝐈𝐕𝐀𝐌 𝐌𝟐𝐌 𝐁𝐎𝐓 — 𝐂𝐎𝐍𝐅𝐈𝐆
# ==========================================================
BOT_TOKEN = "9255980479:AAGEbN6tTM-WALKanxl4Xpvh4MZ8VrP3vBw"

# दोनों Owners के Usernames (हटाए नहीं गए हैं)
OWNER_1_USERNAME = "@VVIPSHIVAM0099"
OWNER_2_USERNAME = "@SULTANxBHAI"

# Owner के numeric Telegram User IDs (पूरे पैनल व नोटिफिकेशन का एक्सेस)
OWNER_IDS = [8959877587, 8923985884]

# Telethon Userbot credentials (Multi-Account Login के लिए)
API_ID = 32947209
API_HASH = "e2015a5e5bbdaa2845df967791da2d45"
SESSIONS_DIR = "sessions"
os.makedirs(SESSIONS_DIR, exist_ok=True)

START_TIME = time.time()

# Telethon check (optional graceful import)
try:
    from telethon import TelegramClient
    from telethon.errors import SessionPasswordNeededError
    from telethon.tl.functions.channels import JoinChannelRequest, LeaveChannelRequest
    from telethon.tl.functions.messages import ImportChatInviteRequest, SendReactionRequest
    from telethon.tl.types import ReactionEmoji
    TELETHON_AVAILABLE = True
except Exception:
    TELETHON_AVAILABLE = False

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
DB_FILE = "m2m_bot.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        name TEXT,
        username TEXT,
        plan_key TEXT,
        expiry_ts REAL DEFAULT 0,
        expired_notified INTEGER DEFAULT 0,
        is_admin INTEGER DEFAULT 0,
        start_count INTEGER DEFAULT 0
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phone TEXT UNIQUE,
        session_name TEXT,
        added_by INTEGER,
        added_by_name TEXT,
        added_at REAL,
        status TEXT DEFAULT 'active'
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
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
    c.execute("""CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action TEXT,
        target TEXT,
        count INTEGER DEFAULT 0,
        created_at REAL
    )""")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('owner_1', ?)", (OWNER_1_USERNAME,))
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('owner_2', ?)", (OWNER_2_USERNAME,))
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('today_joins', '0')")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('active_vc', '0')")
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
    c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
    conn.commit()
    conn.close()

def inc_setting(key, amount=1):
    val = int(get_setting(key, "0")) + amount
    set_setting(key, val)
    return val

def is_owner(user_id):
    return user_id in OWNER_IDS

def is_admin(user_id):
    if is_owner(user_id):
        return True
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT is_admin FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    return bool(row and row[0] == 1)

def has_access(user_id):
    if is_owner(user_id) or is_admin(user_id):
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

def register_user(user):
    name = (user.first_name or "") + (" " + user.last_name if user.last_name else "")
    uname = f"@{user.username}" if user.username else "No Username"
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""INSERT INTO users (user_id, name, username, start_count)
                 VALUES (?, ?, ?, 1)
                 ON CONFLICT(user_id) DO UPDATE SET
                 name=excluded.name,
                 username=excluded.username,
                 start_count=start_count + 1""", (user.id, name.strip(), uname))
    c.execute("SELECT start_count FROM users WHERE user_id=?", (user.id,))
    starts = c.fetchone()[0]
    conn.commit()
    conn.close()
    return name.strip(), uname, starts

def get_all_users():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    rows = [r[0] for r in c.fetchall()]
    conn.close()
    return rows

def get_total_accounts():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM accounts WHERE status='active'")
    cnt = c.fetchone()[0]
    conn.close()
    return cnt

def get_accounts_list():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, phone, added_by, added_by_name, session_name FROM accounts WHERE status='active'")
    rows = c.fetchall()
    conn.close()
    return rows

def log_action(user_id, action, target, count=0):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO logs (user_id, action, target, count, created_at) VALUES (?, ?, ?, ?, ?)",
              (user_id, action, target, count, time.time()))
    conn.commit()
    conn.close()

def notify_owners(text):
    for oid in OWNER_IDS:
        try:
            bot.send_message(oid, text)
        except Exception:
            pass

def get_uptime_str():
    elapsed = int(time.time() - START_TIME)
    hrs, rem = divmod(elapsed, 3600)
    mins = rem // 60
    return f"{hrs}H {mins}M"

init_db()
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

STOP_FLAGS = {"m2m": False, "reaction": False, "vc": False}
USER_STATE = {}
PENDING_CLIENTS = {}  # Telethon login clients

# ==========================================================
#   𝐃𝐀𝐒𝐇𝐁𝐎𝐀𝐑𝐃 𝐓𝐄𝐗𝐓 (बिना किसी फालतू * स्टार के)
# ==========================================================
def build_panel_text(user):
    name = (user.first_name or "USER").upper()
    total_acc = get_total_accounts()
    today_joins = get_setting("today_joins", "0")
    active_vc = get_setting("active_vc", "0")
    uptime = get_uptime_str()
    return (
        f"🙏 <b>𝐍𝐀𝐌𝐀𝐒𝐓𝐄 {name}!</b>
"
        f"🫡 <b>𝐇𝐀𝐀𝐍 𝐉𝐈 𝐒𝐈𝐑, 𝐌𝐀𝐈𝐍 𝐒𝐓𝐀𝐑𝐓 𝐇𝐎 𝐂𝐇𝐔𝐊𝐀 𝐇𝐔𝐍!</b>

"
        f"🔥 <b>𝐒𝐔𝐋𝐓𝐀𝐍 𝐗 𝐒𝐇𝐈𝐕𝐀𝐌 𝐌𝟐𝐌 𝐏𝐀𝐍𝐄𝐋</b> 🔥
"
        f"━━━━━━━━━━━━━━━━━━━━
"
        f"💀 <b>𝐓𝐎𝐓𝐀𝐋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 :</b> <code>{total_acc}</code>
"
        f"⚡ <b>𝐓𝐎𝐃𝐀𝐘 𝐉𝐎𝐈𝐍𝐒/𝐕𝐎𝐓𝐄𝐒 :</b> <code>{today_joins}</code>
"
        f"🎙️ <b>𝐕𝐎𝐈𝐂𝐄 𝐂𝐇𝐀𝐓𝐒 :</b> <code>{active_vc}</code>
"
        f"⏱️ <b>𝐔𝐏𝐓𝐈𝐌𝐄 :</b> <code>{uptime}</code>
"
        f"🔴 <b>𝐒𝐘𝐒𝐓𝐄𝐌 𝐒𝐓𝐀𝐓𝐔𝐒 :</b> <b>𝐎𝐍𝐋𝐈𝐍𝐄 (𝐃𝐀𝐑𝐊 𝐌𝐎𝐃𝐄)</b>
"
        f"🛡️ <b>𝐀𝐃𝐌𝐈𝐍 𝐒𝐇𝐈𝐄𝐋𝐃 :</b> <b>𝐀𝐂𝐓𝐈𝐕𝐄</b> 🔒
"
        f"━━━━━━━━━━━━━━━━━━━━"
    )

# ==========================================================
#   𝐊𝐄𝐘𝐁𝐎𝐀𝐑𝐃𝐒 (मोटे-मोटे अक्षरों में, बिना किसी * के)
# ==========================================================
def no_access_markup():
    m = types.InlineKeyboardMarkup(row_width=1)
    for k, p in PLANS.items():
        m.add(types.InlineKeyboardButton(p["label"], callback_data=f"buy_{k}"))
    o1 = get_setting("owner_1", OWNER_1_USERNAME).lstrip("@")
    o2 = get_setting("owner_2", OWNER_2_USERNAME).lstrip("@")
    m.row(
        types.InlineKeyboardButton("👑 𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑 𝟏", url=f"https://t.me/{o1}"),
        types.InlineKeyboardButton("👑 𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑 𝟐", url=f"https://t.me/{o2}"),
    )
    return m

def main_menu_markup(user_id):
    m = types.InlineKeyboardMarkup(row_width=2)
    # 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 से 𝐕𝐈𝐄𝐖𝐒 𝐌𝐄𝐍𝐔 तक — हर एक्सेस वाले यूज़र को दिखेगा
    m.add(types.InlineKeyboardButton("➕ 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", callback_data="act_add_acc"))
    m.row(
        types.InlineKeyboardButton("🚀 𝐉𝐎𝐈𝐍 / 𝐑𝐄𝐐𝐔𝐄𝐒𝐓", callback_data="act_m2m"),
        types.InlineKeyboardButton("📤 𝐋𝐄𝐀𝐕𝐄 𝐂𝐇𝐀𝐓", callback_data="act_leave_chat"),
    )
    m.row(
        types.InlineKeyboardButton("🎙️ 𝐉𝐎𝐈𝐍 𝐕𝐂", callback_data="act_vc"),
        types.InlineKeyboardButton("🔴 𝐋𝐄𝐀𝐕𝐄 𝐕𝐂", callback_data="act_leave_vc"),
    )
    m.row(
        types.InlineKeyboardButton("✋ 𝐇𝐀𝐍𝐃 𝐔𝐏 𝐕𝐂", callback_data="act_handup_vc"),
        types.InlineKeyboardButton("📋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 𝐋𝐈𝐒𝐓", callback_data="act_acc_list"),
    )
    m.row(
        types.InlineKeyboardButton("⚡ 𝐑𝐄𝐀𝐂𝐓 + 𝐕𝐈𝐄𝐖", callback_data="act_react_view"),
        types.InlineKeyboardButton("💥 𝐌𝐔𝐋𝐓𝐈 𝐑𝐄𝐀𝐂𝐓", callback_data="act_reaction"),
    )
    m.add(types.InlineKeyboardButton("🗳️ 𝐀𝐔𝐓𝐎 𝐏𝐎𝐋𝐋 𝐕𝐎𝐓𝐄", callback_data="act_poll"))
    m.add(types.InlineKeyboardButton("🎯 𝐓𝐀𝐑𝐆𝐄𝐓 𝐌𝐒𝐆", callback_data="act_target_msg"))
    m.add(types.InlineKeyboardButton("👁️ 𝐕𝐈𝐄𝐖𝐒 𝐌𝐄𝐍𝐔", callback_data="act_views_menu"))

    # नीचे के कंट्रोल बटन केवल 𝐎𝐖𝐍𝐄𝐑 को दिखेंगे
    if is_owner(user_id):
        m.row(
            types.InlineKeyboardButton("📊 𝐑𝐄𝐅𝐑𝐄𝐒𝐇 𝐏𝐀𝐍𝐄𝐋", callback_data="own_refresh"),
            types.InlineKeyboardButton("🧹 𝐂𝐋𝐄𝐀𝐑 𝐀𝐂𝐂𝐒", callback_data="own_clear_accs"),
        )
        m.row(
            types.InlineKeyboardButton("🧪 𝐓𝐄𝐒𝐓 𝐀𝐂𝐂𝐒", callback_data="own_test_accs"),
            types.InlineKeyboardButton("📈 𝐒𝐓𝐀𝐓𝐒 𝐑𝐄𝐒𝐄𝐓", callback_data="own_stats_reset"),
        )
        m.row(
            types.InlineKeyboardButton("💾 𝐁𝐀𝐂𝐊𝐔𝐏 𝐃𝐁", callback_data="own_backup_db"),
            types.InlineKeyboardButton("🗑️ 𝐑𝐄𝐌𝐎𝐕𝐄 𝐃𝐄𝐀𝐃", callback_data="own_remove_dead"),
        )
        m.row(
            types.InlineKeyboardButton("📋 𝐔𝐒𝐄𝐑 𝐑𝐄𝐏𝐎𝐑𝐓", callback_data="own_user_report"),
            types.InlineKeyboardButton("📢 𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓", callback_data="own_broadcast"),
        )
        m.add(types.InlineKeyboardButton("👑 𝐀𝐃𝐌𝐈𝐍 𝐀𝐂𝐂𝐄𝐒𝐒", callback_data="own_admin_access"))
        m.row(
            types.InlineKeyboardButton("💳 𝐒𝐄𝐓 𝐐𝐑 𝐂𝐎𝐃𝐄", callback_data="own_set_qr"),
            types.InlineKeyboardButton("👑 𝐒𝐖𝐈𝐓𝐂𝐇 𝐎𝐖𝐍𝐄𝐑", callback_data="own_switch_owner"),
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
                        f"⚠️ <b>आपका प्लान खत्म हो गया है!</b>

"
                        f"<b>𝐏𝐥𝐚𝐧:</b> <b>{plan_name}</b>
"
                        f"<b>दोबारा 𝐀𝐜𝐜𝐞𝐬𝐬 लेने के लिए नीचे से नया प्लान चुनें या 𝐎𝐰𝐧𝐞𝐫 को 𝐃𝐌 करें।</b>",
                        reply_markup=no_access_markup()
                    )
                except Exception:
                    pass
            conn.commit()
            conn.close()
        except Exception as e:
            print("Expiry watcher error:", e)
        time.sleep(30)

# ==========================================================
#   /𝐬𝐭𝐚𝐫𝐭 𝐂𝐎𝐌𝐌𝐀𝐍𝐃 (Owner को Live Alert)
# ==========================================================
@bot.message_handler(commands=["start"])
def cmd_start(message):
    name, uname, starts = register_user(message.from_user)
    uid = message.from_user.id
    access_ok = has_access(uid)

    # Owner को Live Notification भेजना
    if not is_owner(uid):
        status_txt = "APPROVED ✅" if access_ok else "NOT APPROVED ❌"
        notify_owners(
            f"🔔 <b>𝐔𝐒𝐄𝐑 𝐒𝐓𝐀𝐑𝐓𝐄𝐃 𝐁𝐎𝐓!</b>
"
            f"👤 <b>𝐍𝐀𝐌𝐄 :</b> {name}
"
            f"🆔 <b>𝐔𝐒𝐄𝐑 𝐈𝐃 :</b> <code>{uid}</code>
"
            f"🔗 <b>𝐔𝐒𝐄𝐑𝐍𝐀𝐌𝐄 :</b> {uname}
"
            f"🛡️ <b>𝐀𝐂𝐂𝐄𝐒𝐒 :</b> <b>{status_txt}</b>
"
            f"🔢 <b>𝐓𝐎𝐓𝐀𝐋 𝐒𝐓𝐀𝐑𝐓𝐒 :</b> <code>{starts}</code>"
        )

    if not access_ok:
        o1 = get_setting("owner_1", OWNER_1_USERNAME)
        o2 = get_setting("owner_2", OWNER_2_USERNAME)
        bot.send_message(
            message.chat.id,
            f"🔥 <b>𝐒𝐔𝐋𝐓𝐀𝐍 𝐗 𝐒𝐇𝐈𝐕𝐀𝐌 𝐌𝟐𝐌 𝐁𝐎𝐓</b> 🔥
"
            f"━━━━━━━━━━━━━━━━━━━━
"
            f"👑 <b>𝐎𝐖𝐍𝐄𝐑 𝟏:</b> {o1}
"
            f"👑 <b>𝐎𝐖𝐍𝐄𝐑 𝟐:</b> {o2}
"
            f"━━━━━━━━━━━━━━━━━━━━

"
            f"⛔ <b>आपके पास 𝐀𝐂𝐂𝐄𝐒𝐒 नहीं है!</b>

"
            f"<b>𝐀𝐂𝐂𝐄𝐒𝐒 लेने के लिए नीचे दिए गए प्लान चुनें (𝟑 घंटे का ट्रस्ट प्लान भी उपलब्ध है) या सीधे 𝐎𝐖𝐍𝐄𝐑 से संपर्क करें:</b>",
            reply_markup=no_access_markup()
        )
        return

    bot.send_message(
        message.chat.id,
        build_panel_text(message.from_user),
        reply_markup=main_menu_markup(uid)
    )

# ==========================================================
#   𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 (Telethon Phone -> OTP -> 2FA Login)

    threading.Thread(target=runner, daemon=True).start()

def save_new_account(uid, user, phone, session_name, chat_id):
    name = (user.first_name or "") + (" " + user.last_name if user.last_name else "")
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""INSERT OR REPLACE INTO accounts (phone, session_name, added_by, added_by_name, added_at, status)
                 VALUES (?, ?, ?, ?, ?, 'active')""",
              (phone, session_name, uid, name.strip(), time.time()))
    conn.commit()
    conn.close()
    total = get_total_accounts()
    bot.send_message(
        chat_id,
        f"✅ <b>𝐀𝐂𝐂𝐎𝐔𝐍𝐓 𝐀𝐃𝐃𝐄𝐃!</b>
"
        f"📱 <b>𝐍𝐔𝐌𝐁𝐄𝐑 :</b> <code>{phone}</code>
"
        f"💀 <b>𝐓𝐎𝐓𝐀𝐋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 :</b> <code>{total}</code>"
    )
    # Owner को Live Alert
    notify_owners(
        f"➕ <b>𝐍𝐄𝐖 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 𝐀𝐃𝐃𝐄𝐃!</b>
"
        f"👤 <b>𝐔𝐒𝐄𝐑 :</b> <code>{uid}</code> ({name.strip()})
"
        f"📱 <b>𝐍𝐔𝐌𝐁𝐄𝐑 :</b> <code>{phone}</code>
"
        f"💀 <b>𝐓𝐎𝐓𝐀𝐋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 :</b> <code>{total}</code>"
    )

# ==========================================================
#   𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 𝐋𝐈𝐒𝐓
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "act_acc_list")
def cb_acc_list(call):
    if not has_access(call.from_user.id):
        bot.answer_callback_query(call.id, "⛔ 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!", show_alert=True)
        return
    rows = get_accounts_list()
    if not rows:
        bot.answer_callback_query(call.id, "⚠️ अभी कोई अकाउंट ऐड नहीं है!", show_alert=True)
        return
    txt = f"📋 <b>𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 𝐋𝐈𝐒𝐓 ({len(rows)})</b>
━━━━━━━━━━━━━━━━━━━━
"
    for i, r in enumerate(rows[:30], 1):
        txt += f"<b>{i}.</b> <code>{r[1]}</code> — <i>Added by {r[3]}</i>
"
    bot.send_message(call.message.chat.id, txt)
    bot.answer_callback_query(call.id)

# ==========================================================
#   𝐏𝐀𝐘𝐌𝐄𝐍𝐓 & 𝐐𝐑 𝐂𝐎𝐃𝐄 𝐅𝐋𝐎𝐖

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
        f"💳 <b>{plan['label']}</b>
"
        f"<b>𝐀𝐦𝐨𝐮𝐧𝐭:</b> <b>₹{plan['price']}</b>

"
        "<b>𝟏️⃣ ऊपर दिए गए 𝐐𝐑 पर पेमेंट करें।</b>
"
        "<b>𝟐️⃣ पेमेंट होने के बाद 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 (𝐏𝐡𝐨𝐭𝐨) भेजें और 𝐜𝐚𝐩𝐭𝐢𝐨𝐧 में 𝐔𝐓𝐑 𝐍𝐮𝐦𝐛𝐞𝐫 लिखें।</b>
"
        "<b>𝟑️⃣ 𝐎𝐰𝐧𝐞𝐫 𝐂𝐨𝐧𝐟𝐢𝐫𝐦 करते ही आपको तुरंत 𝐀𝐜𝐜𝐞𝐬𝐬 मिल जाएगा!</b>"
    )
    if qr_file_id:
        bot.send_photo(call.message.chat.id, qr_file_id, caption=caption)
    else:
        bot.send_message(
            call.message.chat.id,
            caption + "

⚠️ <b><i>(𝐎𝐰𝐧𝐞𝐫 ने अभी 𝐐𝐑 कोड सेट नहीं किया है — कृपया 𝐎𝐰𝐧𝐞𝐫 से संपर्क करें।)</i></b>",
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

    bot.send_message(user_chat_id, "⏳ <b>आपका पेमेंट प्रूफ 𝐎𝐰𝐧𝐞𝐫 को भेज दिया गया है। 𝐂𝐨𝐧𝐟𝐢𝐫𝐦 होते ही आपको 𝐀𝐜𝐜𝐞𝐬𝐬 मिल जाएगा!</b>")

    m = types.InlineKeyboardMarkup()
    m.row(
        types.InlineKeyboardButton("✅ 𝐀𝐩𝐩𝐫𝐨𝐯𝐞", callback_data=f"pay_ok_{pay_id}"),
        types.InlineKeyboardButton("❌ 𝐑𝐞𝐣𝐞𝐜𝐭", callback_data=f"pay_no_{pay_id}"),
    )
    info = (
        f"💰 <b>नया पेमेंट 𝐑𝐞𝐪𝐮𝐞𝐬𝐭 (#{pay_id})</b>
"
        f"<b>𝐔𝐬𝐞𝐫 𝐈𝐃:</b> <code>{user_id}</code>
"
        f"<b>𝐏𝐥𝐚𝐧:</b> <b>{plan['label']}</b>
"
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
            f"🎉 <b>𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐂𝐨𝐧𝐟𝐢𝐫𝐦𝐞𝐝!</b>
<b>आपको {plan['label']} का 𝐀𝐜𝐜𝐞𝐬𝐬 मिल गया है।</b>",
            reply_markup=main_menu_markup(uid)
        )
        bot.answer_callback_query(call.id, "✅ 𝐀𝐩𝐩𝐫𝐨𝐯𝐞𝐝 & 𝐀𝐜𝐜𝐞𝐬𝐬 𝐆𝐫𝐚𝐧𝐭𝐞𝐝!")
    else:
        bot.send_message(uid, "❌ <b>आपका पेमेंट प्रूफ 𝐑𝐞𝐣𝐞𝐜𝐭 कर दिया गया है। दोबारा ट्राई करें या 𝐎𝐰𝐧𝐞𝐫 को 𝐃𝐌 करें।</b>")
        bot.answer_callback_query(call.id, "❌ 𝐑𝐞𝐣𝐞𝐜𝐭𝐞𝐝")

# ==========================================================
#   𝐎𝐖𝐍𝐄𝐑 𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓 (𝐏𝐇𝐎𝐓𝐎 + 𝐓𝐄𝐗𝐓) & "देख लिया" 𝐂𝐎𝐔𝐍𝐓𝐄𝐑
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "own_broadcast")
def cb_owner_broadcast(call):
    if not is_owner(call.from_user.id):
        return
    USER_STATE[call.from_user.id] = {"step": "broadcast"}
    bot.send_message(
        call.message.chat.id,
        "📢 <b>𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓 भेजें:</b>
<b>अब एक 𝐏𝐡𝐨𝐭𝐨 (𝐜𝐚𝐩𝐭𝐢𝐨𝐧 के साथ) या सिर्फ 𝐓𝐞𝐱𝐭 𝐌𝐞𝐬𝐬𝐚𝐠𝐞 भेजें। सब यूज़र्स को दिखेगा!</b>"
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
    bot.send_message(owner_chat_id, f"✅ <b>𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓 #{bid} — {sent} यूज़र्स को भेजा गया!</b>")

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
        notify_owners(f"👁️ <b>𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓 #{bid} — अब तक {total_seen} बंदों ने देख लिया है।</b>")

# ==========================================================
#   𝐎𝐖𝐍𝐄𝐑 𝐓𝐎𝐎𝐋𝐒 (ADMIN ACCESS, USER REPORT, REFRESH, CLEAR, STATS, BACKUP)
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data == "own_refresh")
def cb_own_refresh(call):
    if not is_owner(call.from_user.id):
        return
    try:
        bot.edit_message_text(
            build_panel_text(call.from_user),
            call.message.chat.id,
            call.message.message_id,
            reply_markup=main_menu_markup(call.from_user.id)
        )
    except Exception:
        pass
    bot.answer_callback_query(call.id, "📊 Panel Refreshed!")

@bot.callback_query_handler(func=lambda c: c.data == "own_clear_accs")
def cb_own_clear_accs(call):
    if not is_owner(call.from_user.id):
        return
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM accounts")
    conn.commit()
    conn.close()
    bot.answer_callback_query(call.id, "🧹 All Accounts Cleared!", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data == "own_stats_reset")
def cb_own_stats_reset(call):
    if not is_owner(call.from_user.id):
        return
    set_setting("today_joins", "0")
    set_setting("active_vc", "0")
    bot.answer_callback_query(call.id, "📈 Stats Reset to 0!", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data == "own_backup_db")
def cb_own_backup_db(call):
    if not is_owner(call.from_user.id):
        return
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "rb") as f:
            bot.send_document(call.message.chat.id, f, caption="💾 <b>Database Backup</b>")
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data == "own_user_report")
def cb_own_user_report(call):
    if not is_owner(call.from_user.id):
        return
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT user_id, name, username, plan_key, expiry_ts, is_admin, start_count FROM users")
    users = c.fetchall()
    conn.close()
    now = time.time()
    premium_list, free_list, admin_list = [], [], []
    for u in users:
        uid, name, uname, pkey, exp, adm, sc = u
        tag = f"<code>{uid}</code> ({name}) {uname} [Starts: {sc}]"
        if adm == 1:
            admin_list.append(tag)
        if exp and exp > now:
            premium_list.append(f"{tag} — {pkey}")
        else:
            free_list.append(tag)
    msg = (
        f"📋 <b>𝐔𝐒𝐄𝐑 𝐑𝐄𝐏𝐎𝐑𝐓</b>
"
        f"━━━━━━━━━━━━━━━━━━━━
"
        f"👑 <b>𝐀𝐃𝐌𝐈𝐍𝐒 ({len(admin_list)}):</b>
" + ("
".join(admin_list[:10]) or "None") + "

"
        f"💎 <b>𝐏𝐑𝐄𝐌𝐈𝐔𝐌 / 𝐏𝐀𝐈𝐃 ({len(premium_list)}):</b>
" + ("
".join(premium_list[:15]) or "None") + "

"
        f"👤 <b>𝐅𝐑𝐄𝐄 / 𝐍𝐎 𝐏𝐋𝐀𝐍 ({len(free_list)}):</b>
" + ("
".join(free_list[:15]) or "None")
    )
    bot.send_message(call.message.chat.id, msg)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data == "own_admin_access")
def cb_own_admin_access(call):
    if not is_owner(call.from_user.id):
        return
    m = types.InlineKeyboardMarkup(row_width=2)
    m.add(
        types.InlineKeyboardButton("➕ 𝐀𝐃𝐃 𝐀𝐃𝐌𝐈𝐍", callback_data="adm_add"),
        types.InlineKeyboardButton("➖ 𝐑𝐄𝐌𝐎𝐕𝐄 𝐀𝐃𝐌𝐈𝐍", callback_data="adm_rem"),
    )
    m.add(types.InlineKeyboardButton("🎁 𝐆𝐈𝐕𝐄 𝐏𝐋𝐀𝐍 𝐀𝐂𝐂𝐄𝐒𝐒", callback_data="adm_give_plan"))
    bot.send_message(call.message.chat.id, "👑 <b>𝐀𝐃𝐌𝐈𝐍 & 𝐀𝐂𝐂𝐄𝐒𝐒 𝐌𝐀𝐍𝐀𝐆𝐄𝐌𝐄𝐍𝐓</b>", reply_markup=m)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data in ("adm_add", "adm_rem"))
def cb_adm_toggle(call):
    if not is_owner(call.from_user.id):
        return
    action = "add_admin" if call.data == "adm_add" else "rem_admin"
    USER_STATE[call.from_user.id] = {"step": action}
    bot.send_message(call.message.chat.id, "<b>उस User का numeric Telegram User ID भेजें:</b>")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and is_owner(m.from_user.id) and USER_STATE.get(m.from_user.id, {}).get("step") in ("add_admin", "rem_admin"))
def handle_admin_toggle(message):
    step = USER_STATE.pop(message.from_user.id)["step"]
    try:
        target_id = int(message.text.strip())
    except ValueError:
        bot.reply_to(message, "⚠️ सही numeric User ID भेजें!")
        return
    val = 1 if step == "add_admin" else 0
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO users (user_id, is_admin) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET is_admin=excluded.is_admin", (target_id, val))
    conn.commit()
    conn.close()
    txt = "✅ Admin बना दिया गया!" if val == 1 else "🗑️ Admin से हटा दिया गया!"
    bot.reply_to(message, f"<b>{target_id}</b> — {txt}")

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
        f"<b>𝐂𝐮𝐫𝐫𝐞𝐧𝐭 𝐎𝐰𝐧𝐞𝐫 𝟏 (𝐏𝐞𝐫𝐦𝐚𝐧𝐞𝐧𝐭):</b> {o1}
<b>𝐂𝐮𝐫𝐫𝐞𝐧𝐭 𝐎𝐰𝐧𝐞𝐫 𝟐:</b> {o2}

"
        "<b>𝐎𝐰𝐧𝐞𝐫 𝟐 का नया @𝐮𝐬𝐞𝐫𝐧𝐚𝐦𝐞 भेजें:</b>"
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

@bot.callback_query_handler(func=lambda c: c.data in ("own_test_accs", "own_remove_dead"))
def cb_own_misc_accs(call):
    if not is_owner(call.from_user.id):
        return
    bot.answer_callback_query(call.id, f"💀 Total Active Accounts: {get_total_accounts()}", show_alert=True)

# ==========================================================
#   𝐔𝐒𝐄𝐑 𝐀𝐂𝐓𝐈𝐎𝐍𝐒: 𝐉𝐎𝐈𝐍/𝐑𝐄𝐐𝐔𝐄𝐒𝐓 (𝐋𝐄𝐀𝐕𝐄 & 𝐑𝐄𝐉𝐎𝐈𝐍), 𝐕𝐂, 𝐑𝐄𝐀𝐂𝐓, 𝐕𝐈𝐄𝐖𝐒
# ==========================================================
@bot.callback_query_handler(func=lambda c: c.data.startswith("act_stop_"))
def cb_stop(call):
    target = call.data.replace("act_stop_", "")
    if target == "all":
        for k in STOP_FLAGS:
            STOP_FLAGS[k] = True
    else:
        STOP_FLAGS[target] = True
    bot.answer_callback_query(call.id, "🛑 रोक दिया गया!", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data == "act_m2m")
def cb_act_m2m(call):
    if not has_access(call.from_user.id):
        bot.answer_callback_query(call.id, "⛔ 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!", show_alert=True)
        return
    STOP_FLAGS["m2m"] = False
    USER_STATE[call.from_user.id] = {"step": "m2m_channel"}
    bot.send_message(
        call.message.chat.id,
        "🚀 <b>𝐉𝐎𝐈𝐍 / 𝐑𝐄𝐐𝐔𝐄𝐒𝐓 (𝐋𝐄𝐀𝐕𝐄 & 𝐑𝐄𝐉𝐎𝐈𝐍)</b>
"
        "<b>चैनल का <code>@username</code> या 𝐈𝐧𝐯𝐢𝐭𝐞 𝐋𝐢𝐧𝐤 भेजें।</b>
"
        "<b><i>(𝟏 𝐈𝐃 भी होगी तो पहले 𝐋𝐞𝐚𝐯𝐞 करके दोबारा 𝐉𝐨𝐢𝐧/𝐑𝐞𝐪𝐮𝐞𝐬𝐭 भेजेगी!)</i></b>",
        reply_markup=stop_markup("m2m")
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "m2m_channel")
def handle_m2m_channel(message):
    channel = message.text.strip()
    uid = message.from_user.id
    USER_STATE.pop(uid, None)
    accs = get_accounts_list()
    if not accs:
        bot.send_message(message.chat.id, "⚠️ <b>कोई अकाउंट ऐड नहीं है! पहले ➕ 𝐀𝐃𝐃 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 से अकाउंट जोड़ें।</b>")
        return

    bot.send_message(
        message.chat.id,
        f"🔄 <b>𝐉𝐎𝐈𝐍 / 𝐑𝐄𝐐𝐔𝐄𝐒𝐓 𝐒𝐓𝐀𝐑𝐓𝐄𝐃:</b> <code>{channel}</code>
"
        f"💀 <b>𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 :</b> <code>{len(accs)}</code>
"
        f"<b>𝐋𝐞𝐚𝐯𝐞 → 𝐑𝐞𝐣𝐨𝐢𝐧 चल रहा है...</b>",
        reply_markup=stop_markup("m2m")
    )

    def run_joins():
        done = 0
        if TELETHON_AVAILABLE:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            for acc in accs:
                if STOP_FLAGS["m2m"]:
                    break
                session_name = acc[4]
                async def do_one():
                    client = TelegramClient(session_name, API_ID, API_HASH)
                    await client.connect()
                    try:
                        # पहले Leave करें (अगर पहले से Join है)
                        try:
                            await client(LeaveChannelRequest(channel))
                        except Exception:
                            pass
                        # फिर दोबारा Join/Request भेजें
                        if "t.me/+" in channel or "joinchat/" in channel:
                            h = channel.split("+")[-1].split("/")[-1]
                            await client(ImportChatInviteRequest(h))
                        else:
                            await client(JoinChannelRequest(channel))
                        return True
                    except Exception:
                        return False
                    finally:
                        await client.disconnect()
                ok = loop.run_until_complete(do_one())
                if ok:
                    done += 1
        inc_setting("today_joins", done)
        log_action(uid, "JOIN/REQUEST", channel, done)
        bot.send_message(message.chat.id, f"✅ <b>DONE!</b> <code>{done}/{len(accs)}</code> <b>अकाउंट्स ने Join/Request भेजा:</b> <code>{channel}</code>")
        # Owner को लाइव रिपोर्ट
        notify_owners(
            f"🚀 <b>𝐉𝐎𝐈𝐍 / 𝐑𝐄𝐐𝐔𝐄𝐒𝐓 𝐀𝐋𝐄𝐑𝐓</b>
"
            f"👤 <b>𝐔𝐒𝐄𝐑 :</b> <code>{uid}</code>
"
            f"🔗 <b>𝐂𝐇𝐀𝐍𝐍𝐄𝐋 :</b> <code>{channel}</code>
"
            f"✅ <b>𝐒𝐄𝐍𝐓 :</b> <code>{done}</code>"
        )

    threading.Thread(target=run_joins, daemon=True).start()

@bot.callback_query_handler(func=lambda c: c.data in ("act_vc", "act_leave_vc", "act_handup_vc", "act_leave_chat", "act_react_view", "act_reaction", "act_poll", "act_target_msg", "act_views_menu"))
def cb_user_features(call):
    if not has_access(call.from_user.id):
        bot.answer_callback_query(call.id, "⛔ 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!", show_alert=True)
        return
    accs = get_total_accounts()
    if accs == 0:
        bot.answer_callback_query(call.id, "⚠️ पहले ➕ ADD ACCOUNT से कम से कम 1 अकाउंट जोड़ें!", show_alert=True)
        return
    labels = {
        "act_vc": "🎙️ <b>𝐉𝐎𝐈𝐍 𝐕𝐂</b> — चैनल/ग्रुप का <code>@username</code> भेजें (1 ID भी VC में आएगी):",
        "act_leave_vc": "🔴 <b>𝐋𝐄𝐀𝐕𝐄 𝐕𝐂</b> — चैनल/ग्रुप का <code>@username</code> भेजें:",
        "act_handup_vc": "✋ <b>𝐇𝐀𝐍𝐃 𝐔𝐏 𝐕𝐂</b> — चैनल/ग्रुप का <code>@username</code> भेजें:",
        "act_leave_chat": "📤 <b>𝐋𝐄𝐀𝐕𝐄 𝐂𝐇𝐀𝐓</b> — चैनल/ग्रुप का <code>@username</code> भेजें:",
        "act_react_view": "⚡ <b>𝐑𝐄𝐀𝐂𝐓 + 𝐕𝐈𝐄𝐖</b> — पोस्ट लिंक भेजें:",
        "act_reaction": "💥 <b>𝐌𝐔𝐋𝐓𝐈 𝐑𝐄𝐀𝐂𝐓</b> — पोस्ट लिंक भेजें:",
        "act_poll": "🗳️ <b>𝐀𝐔𝐓𝐎 𝐏𝐎𝐋𝐋 𝐕𝐎𝐓𝐄</b> — पोल पोस्ट लिंक भेजें:",
        "act_target_msg": "🎯 <b>𝐓𝐀𝐑𝐆𝐄𝐓 𝐌𝐒𝐆</b> — टारगेट यूज़र/ग्रुप और मैसेज भेजें:",
        "act_views_menu": "👁️ <b>𝐕𝐈𝐄𝐖𝐒 𝐌𝐄𝐍𝐔</b> — पोस्ट लिंक भेजें (Total Active Accounts: " + str(accs) + "):",
    }
    STOP_FLAGS["vc"] = False
    STOP_FLAGS["reaction"] = False
    bot.send_message(call.message.chat.id, labels[call.data], reply_markup=stop_markup("all"))
    bot.answer_callback_query(call.id)

# ==========================================================
#   𝐒𝐓𝐀𝐑𝐓 𝐁𝐎𝐓
# ==========================================================
if __name__ == "__main__":
    threading.Thread(target=expiry_watcher, daemon=True).start()
    print("𝐒𝐔𝐋𝐓𝐀𝐍 𝐗 𝐒𝐇𝐈𝐕𝐀𝐌 𝐌𝟐𝐌 𝐁𝐎𝐓 is running...")
    bot.infinity_polling(skip_pen
        
      
    
