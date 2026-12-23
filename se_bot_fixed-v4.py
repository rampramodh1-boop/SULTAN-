import os
import time
import sqlite3
import threading
import asyncio
import telebot
from telebot import types

# ==========================================================
#   𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓  —  𝐂𝐎𝐍𝐅𝐈𝐆 (यहाँ अपनी ID डालें)
# ==========================================================
BOT_TOKEN = "9255980479:AAGEbN6tTM-WALKanxl4Xpvh4MZ8VrP3vBw"

# दोनों Owners के Usernames (हटाए नहीं गए हैं)
OWNER_1_USERNAME = "@VVIPSHIVAM0099"
OWNER_2_USERNAME = "@SULTANxBHAI"

# Owner के numeric Telegram User IDs (कमांड/पैनल एक्सेस के लिए)
OWNER_IDS = [8959877587, 8923985884]

# Telethon Userbot credentials (अगर आप Pyrogram/Telethon सेशंस जोड़ते हैं)
API_ID = 32947209
API_HASH = "e2015a5e5bbdaa2845df967791da2d45"
SESSIONS_DIR = "sessions"  # इस फोल्डर में अपनी .session फाइल्स रखें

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
        username TEXT,
        plan_key TEXT,
        expiry_ts REAL DEFAULT 0,
        expired_notified INTEGER DEFAULT 0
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
    # Default Owners in settings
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

def register_user(user):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
              (user.id, f"@{user.username}" if user.username else str(user.id)))
    conn.commit()
    conn.close()

def get_all_users():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    rows = [r[0] for r in c.fetchall()]
    conn.close()
    return rows

init_db()
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

# Stop flags for multi-account tasks
STOP_FLAGS = {
    "m2m": False,
    "reaction": False,
    "vc": False,
}

# Temporary states
USER_STATE = {}

# ==========================================================
#   𝐊𝐄𝐘𝐁𝐎𝐀𝐑𝐃𝐒 (मोटे-मोटे अक्षरों में)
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
    m.add(
        types.InlineKeyboardButton("📢 𝐂𝐡𝐚𝐧𝐧𝐞𝐥 𝐉𝐨𝐢𝐧 / 𝐌𝟐𝐌", callback_data="act_m2m"),
        types.InlineKeyboardButton("❤️ 𝐌𝐮𝐥𝐭𝐢 𝐑𝐞𝐚𝐜𝐭𝐢𝐨𝐧", callback_data="act_reaction"),
    )
    m.add(
        types.InlineKeyboardButton("🎙️ 𝐕𝐂 𝐉𝐨𝐢𝐧 + 𝐇𝐚𝐧𝐝 𝐔𝐩", callback_data="act_vc"),
        types.InlineKeyboardButton("📅 𝐒𝐜𝐡𝐞𝐝𝐮𝐥𝐞 𝐕𝐂 + 𝐇𝐚𝐧𝐝 𝐔𝐩", callback_data="act_vc_schedule"),
    )
    # हर चीज़ के नीचे STOP बटन
    m.add(
        types.InlineKeyboardButton("🛑 𝐒𝐓𝐎𝐏 𝐀𝐋𝐋 / 𝐑𝐄𝐀𝐂𝐓𝐈𝐎𝐍 / 𝐕𝐂", callback_data="act_stop_all")
    )
    m.add(
        types.InlineKeyboardButton("⏳ 𝐌𝐲 𝐏𝐥𝐚𝐧 𝐒𝐭𝐚𝐭𝐮𝐬", callback_data="my_plan")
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
                        f"⚠️ <b>आपका प्लान खत्म हो गया है!</b>\n\n"
                        f"<b>𝐏𝐥𝐚𝐧:</b> <b>{plan_name}</b>\n"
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
#   /𝐬𝐭𝐚𝐫𝐭 𝐂𝐎𝐌𝐌𝐀𝐍𝐃
# ==========================================================
@bot.message_handler(commands=["start"])
def cmd_start(message):
    register_user(message.from_user)
    uid = message.from_user.id
    o1 = get_setting("owner_1", OWNER_1_USERNAME)
    o2 = get_setting("owner_2", OWNER_2_USERNAME)

    header = (
        f"🔥 <b>𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓</b> 🔥\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"👑 <b>𝐎𝐰𝐧𝐞𝐫 𝟏:</b> {o1}\n"
        f"👑 <b>𝐎𝐰𝐧𝐞𝐫 𝟐:</b> {o2}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
    )

    if not has_access(uid):
        bot.send_message(
            message.chat.id,
            header +
            "⛔ <b>आपके पास 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!</b>\n\n"
            "<b>𝐀𝐜𝐜𝐞𝐬𝐬 लेने के लिए नीचे दिए गए प्लान चुनें (𝟑 घंटे का ट्रस्ट प्लान भी उपलब्ध है) "
            "या सीधे 𝐎𝐰𝐧𝐞𝐫 से संपर्क करें:</b>",
            reply_markup=no_access_markup()
        )
        return

    bot.send_message(
        message.chat.id,
        header + "✅ <b>𝐀𝐜𝐜𝐞𝐬𝐬 𝐀𝐜𝐭𝐢𝐯𝐞!</b> <b>नीचे से अपना काम चुनें:</b>",
        reply_markup=main_menu_markup(uid)
    )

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

    # Owner setting QR code
    if is_owner(uid) and state.get("step") == "set_qr":
        file_id = message.photo[-1].file_id
        set_setting("qr_file_id", file_id)
        USER_STATE.pop(uid, None)
        bot.reply_to(message, "✅ <b>𝐐𝐑 𝐂𝐨𝐝𝐞 सफलतापूर्वक सेव हो गया है!</b>")
        return

    # Owner sending Broadcast Photo + Caption
    if is_owner(uid) and state.get("step") == "broadcast":
        file_id = message.photo[-1].file_id
        caption = message.caption or ""
        USER_STATE.pop(uid, None)
        send_broadcast_to_all(file_id=file_id, text=caption, owner_chat_id=message.chat.id)
        return

    # User sending Payment Proof Photo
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
            f"🎉 <b>𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐂𝐨𝐧𝐟𝐢𝐫𝐦𝐞𝐝!</b>\n<b>आपको {plan['label']} का 𝐀𝐜𝐜𝐞𝐬𝐬 मिल गया है।</b>",
            reply_markup=main_menu_markup(uid)
        )
        bot.answer_callback_query(call.id, "✅ 𝐀𝐩𝐩𝐫𝐨𝐯𝐞𝐝 & 𝐀𝐜𝐜𝐞𝐬𝐬 𝐆𝐫𝐚𝐧𝐭𝐞𝐝!")
    else:
        bot.send_message(uid, "❌ <b>आपका पेमेंट प्रूफ 𝐑𝐞𝐣𝐞𝐜𝐭 कर दिया गया है। सही 𝐔𝐓𝐑/फोटो के साथ दोबारा ट्राई करें या 𝐎𝐰𝐧𝐞𝐫 को 𝐃𝐌 करें।</b>")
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
        "📸 <b>𝐁𝐫𝐨𝐚𝐝𝐜𝐚𝐬𝐭 भेजें:</b>\n<b>अब एक 𝐏𝐡𝐨𝐭𝐨 (𝐜𝐚𝐩𝐭𝐢𝐨𝐧 के साथ) या सिर्फ 𝐓𝐞𝐱𝐭 𝐌𝐞𝐬𝐬𝐚𝐠𝐞 भेजें। "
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

# ==========================================================
#   𝐎𝐖𝐍𝐄𝐑 𝐓𝐎𝐎𝐋𝐒 (𝐒𝐄𝐓 𝐐𝐑 / 𝐒𝐖𝐈𝐓𝐂𝐇 𝐎𝐖𝐍𝐄𝐑 / 𝐔𝐒𝐄𝐑𝐒)
# ==========================================================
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
        "📢 <b>𝐂𝐡𝐚𝐧𝐧𝐞𝐥 𝐉𝐨𝐢𝐧 / 𝐌𝟐𝐌 (𝐋𝐞𝐚𝐯𝐞 & 𝐑𝐞𝐣𝐨𝐢𝐧 𝐄𝐧𝐚𝐛𝐥𝐞𝐝)</b>\n"
        "<b>चैनल का <code>@username</code> या 𝐈𝐧𝐯𝐢𝐭𝐞 𝐋𝐢𝐧𝐤 भेजें।</b>\n"
        "<b><i>(अगर 𝐈𝐃 पहले से 𝐉𝐨𝐢𝐧 है तो बोट पहले 𝐋𝐞𝐚𝐯𝐞 करेगा फिर दोबारा 𝐉𝐨𝐢𝐧 करेगा — दिन में जितनी बार चाहो!)</i></b>",
        reply_markup=stop_markup("m2m")
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text is not None and USER_STATE.get(m.from_user.id, {}).get("step") == "m2m_channel")
def handle_m2m_channel(message):
    channel = message.text.strip()
    USER_STATE.pop(message.from_user.id, None)
    bot.send_message(
        message.chat.id,
        f"🔄 <b>𝐌𝟐𝐌 𝐒𝐭𝐚𝐫𝐭𝐞𝐝:</b> <b>{channel}</b>\n<b>𝐋𝐞𝐚𝐯𝐞 → 𝐑𝐞𝐣𝐨𝐢𝐧 प्रोसेस चल रहा है...</b>",
        reply_markup=stop_markup("m2m")
    )
    # यहाँ अपने Telethon/Pyrogram sessions से leave_and_rejoin(channel) चलाएँ
    # हर iteration में STOP_FLAGS["m2m"] चेक करें

@bot.callback_query_handler(func=lambda c: c.data == "act_reaction")
def cb_act_reaction(call):
    if not has_access(call.from_user.id):
        bot.answer_callback_query(call.id, "⛔ 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!", show_alert=True)
        return
    STOP_FLAGS["reaction"] = False
    bot.send_message(
        call.message.chat.id,
        "❤️ <b>𝐌𝐮𝐥𝐭𝐢𝐩𝐥𝐞 𝐑𝐞𝐚𝐜𝐭𝐢𝐨𝐧 𝐌𝐨𝐝𝐞</b>\n<b>पोस्ट लिंक भेजें — रोकने के लिए नीचे 𝐒𝐓𝐎𝐏 बटन दबाएँ:</b>",
        reply_markup=stop_markup("reaction")
    )
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data in ("act_vc", "act_vc_schedule"))
def cb_act_vc(call):
    if not has_access(call.from_user.id):
        bot.answer_callback_query(call.id, "⛔ 𝐀𝐜𝐜𝐞𝐬𝐬 नहीं है!", show_alert=True)
        return
    STOP_FLAGS["vc"] = False
    mode = "𝐒𝐜𝐡𝐞𝐝𝐮𝐥𝐞 𝐕𝐂 + 𝐇𝐚𝐧𝐝 𝐔𝐩" if call.data == "act_vc_schedule" else "𝐕𝐂 𝐉𝐨𝐢𝐧 + 𝐇𝐚𝐧𝐝 𝐔𝐩"
    bot.send_message(
        call.message.chat.id,
        f"🎙️ <b>{mode}</b>\n"
        "<b>चैनल/ग्रुप का <code>@username</code> भेजें।</b>\n"
        "<b><i>(𝟏 𝐈𝐃 होगी तब भी 𝐕𝐂 𝐉𝐨𝐢𝐧 करेगी और 𝐇𝐚𝐧𝐝 𝐔𝐩 करेगी!)</i></b>",
        reply_markup=stop_markup("vc")
    )
    bot.answer_callback_query(call.id)

# ==========================================================
#   𝐒𝐓𝐀𝐑𝐓 𝐁𝐎𝐓
# ==========================================================
if __name__ == "__main__":
    threading.Thread(target=expiry_watcher, daemon=True).start()
    print("𝐒𝐇𝐈𝐕𝐀𝐌 𝐗 𝐒𝐔𝐋𝐓𝐀𝐍 𝐌𝟐𝐌 𝐁𝐎𝐓 𝐢𝐬 𝐫𝐮𝐧𝐧𝐢𝐧𝐠...")
    bot.infinity_polling(skip_pending=True)
