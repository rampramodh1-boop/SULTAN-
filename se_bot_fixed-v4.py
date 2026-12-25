import os
import json
import time
import asyncio
import threading
from collections import deque
from flask import Flask
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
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
    CheckChatInviteRequest,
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
    ChatInviteAlready,
)
from telethon.errors import (
    SessionPasswordNeededError,
    InviteRequestSentError,
    UserAlreadyParticipantError,
)

# ================= [ 𝐂𝐎𝐍𝐅𝐈𝐆 ] =================
API_ID = 32947209
API_HASH = "e2015a5e5bbdaa2845df967791da2d45"
BOT_TOKEN = "9220083913:AAEZ7IWMA_-0RTEUtlgsNhFS-_UcI7-Hk7g"
OWNER_ID = [8959877587, 8923985884]
OWNER_CONTACT = "@VVIPSHIVAM0099"
DB_FILE = "sultan_shivam_database.json"
START_TIME = time.time()

PLANS = {
    "3h": {"label": "⚡ 𝟯𝗛𝗥𝗦 — ₹𝟯𝟵", "price": 39, "duration_sec": 3 * 3600, "duration_text": "𝟯 𝗛𝗼𝘂𝗿𝘀"},
    "1d": {"label": "🔥 𝟭 𝗗𝗔𝗬 — ₹𝟵𝟵", "price": 99, "duration_sec": 1 * 86400, "duration_text": "𝟭 𝗗𝗮𝘆"},
    "10d": {"label": "💎 𝟭𝟬 𝗗𝗔𝗬𝗦 — ₹𝟮𝟵𝟵", "price": 299, "duration_sec": 10 * 86400, "duration_text": "𝟭𝟬 𝗗𝗮𝘆𝘀"},
    "30d": {"label": "👑 𝟯𝟬 𝗗𝗔𝗬𝗦 — ₹𝟳𝟵𝟵", "price": 799, "duration_sec": 30 * 86400, "duration_text": "𝟯𝟬 𝗗𝗮𝘆𝘀"},
}

# ================= [ 𝟐𝟒/𝟕 𝐊𝐄𝐄𝐏 𝐀𝐋𝐈𝐕𝐄 ] =================
app_web = Flask(__name__)

@app_web.route("/")
def home():
    return "𝐒𝐔𝐋𝐓𝐀𝐍 𝐗 𝐒𝐇𝐈𝐕𝐀𝐌 𝐌𝟐𝐌 𝐁𝐎𝐓 𝐎𝐍𝐋𝐈𝐍𝐄 𝟐𝟒/𝟕!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app_web.run(host="0.0.0.0", port=port, use_reloader=False)

threading.Thread(target=run_web, daemon=True).start()

# ================= [ 𝐃𝐁 ] =================
def is_owner(uid: int) -> bool:
    return uid in OWNER_ID if isinstance(OWNER_ID, (list, tuple, set)) else uid == OWNER_ID

def get_owner_list() -> list:
    return list(OWNER_ID) if isinstance(OWNER_ID, (list, tuple, set)) else [OWNER_ID]

def save_db(data: dict):
    tmp = f"{DB_FILE}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    os.replace(tmp, DB_FILE)

def load_db() -> dict:
    defaults = get_owner_list()
    if not os.path.exists(DB_FILE):
        data = {
            "approved": list(defaults),
            "access_expiry": {},
            "qr_photo_id": None,
            "qr_caption": "",
            "sessions": {},
            "locked_sessions": [],
            "stats": {"joins_votes": 0, "vc_active": 0},
            "known_users": {},
            "user_logs": {},
            "broadcasts": {},
            "pending_payments": {},
        }
        save_db(data)
        return data
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    data.setdefault("approved", [])
    data.setdefault("access_expiry", {})
    data.setdefault("qr_photo_id", None)
    data.setdefault("qr_caption", "")
    data.setdefault("sessions", {})
    data.setdefault("locked_sessions", [])
    data.setdefault("stats", {"joins_votes": 0, "vc_active": 0})
    data["stats"].setdefault("joins_votes", 0)
    data["stats"].setdefault("vc_active", 0)
    data.setdefault("known_users", {})
    data.setdefault("user_logs", {})
    data.setdefault("broadcasts", {})
    data.setdefault("pending_payments", {})
    for oid in defaults:
        if oid not in data["approved"]:
            data["approved"].append(oid)
    save_db(data)
    return data

db = load_db()
user_states = {}
temp_clients = {}

# Persistent connected Telethon clients per phone
session_pool = {}          # phone -> TelegramClient (kept connected)
active_vc_sessions = []    # list of dicts: {"phone": phone, "client": tc, "call": call_obj, "peer": me_peer}
vc_loop_task = None
expiry_loop_task = None
processed_msg_keys = deque(maxlen=500)
stop_flags = {}

async def get_connected_client(phone: str, s_str: str) -> TelegramClient:
    tc = session_pool.get(phone)
    if tc is None:
        tc = TelegramClient(StringSession(s_str), API_ID, API_HASH)
        session_pool[phone] = tc
    if not tc.is_connected():
        await tc.connect()
    return tc

def get_user_log(uid: int) -> dict:
    key = str(uid)
    logs = db.setdefault("user_logs", {})
    if key not in logs:
        logs[key] = {"starts": 0, "ids_added": 0, "requests_sent": 0, "channels": [], "last_active": 0}
    return logs[key]

def record_user_info(user):
    if not user:
        return
    uid = str(user.id)
    known = db.setdefault("known_users", {})
    known[uid] = {
        "name": user.first_name or "User",
        "username": f"@{user.username}" if user.username else "No Username",
        "last_seen": time.time(),
    }
    get_user_log(user.id)["last_active"] = time.time()

def log_user_event(uid: int, field: str, inc: int = 1, channel: str = None):
    log = get_user_log(uid)
    log[field] = log.get(field, 0) + inc
    log["last_active"] = time.time()
    if channel and channel not in log["channels"]:
        log["channels"].append(channel)
    save_db(db)

async def notify_owners(client, text: str, reply_markup=None):
    for oid in get_owner_list():
        try:
            await client.send_message(oid, text, reply_markup=reply_markup)
        except Exception:
            pass

def format_remaining_time(expires_at: float) -> str:
    diff = int(expires_at - time.time())
    if diff <= 0:
        return "𝐄𝐗𝐏𝐈𝐑𝐄𝐃"
    days, rem = divmod(diff, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    return f"{days}𝐃 {hours}𝐇 {minutes}𝐌" if days > 0 else f"{hours}𝐇 {minutes}𝐌"

def is_duplicate_message(message) -> bool:
    key = (message.chat.id, message.id)
    if key in processed_msg_keys:
        return True
    processed_msg_keys.append(key)
    return False

def has_panel_access(uid: int) -> bool:
    if is_owner(uid):
        return True
    if uid not in db["approved"]:
        return False
    exp_info = db.get("access_expiry", {}).get(str(uid))
    if exp_info and time.time() >= exp_info.get("expires_at", 0):
        try:
            db["approved"].remove(uid)
        except ValueError:
            pass
        db["access_expiry"].pop(str(uid), None)
        save_db(db)
        return False
    return True

# ================= [ 𝐁𝐎𝐓 𝐂𝐋𝐈𝐄𝐍𝐓 ] =================
bot = Client(
    "sultan_x_shivam_m2m_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)

def get_uptime() -> str:
    diff = max(0, int(time.time() - START_TIME))
    days, rem = divmod(diff, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    return f"**{days}𝐃 {hours}𝐇 {minutes}𝐌**" if days > 0 else f"**{hours}𝐇 {minutes}𝐌**"

def main_keyboard(uid: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("➕ 𝗔𝗗𝗗 𝗔𝗖𝗖𝗢𝗨𝗡𝗧", callback_data="add_acc")],
        [
            InlineKeyboardButton("🚀 𝗝𝗢𝗜𝗡 / 𝗥𝗘𝗤𝗨𝗘𝗦𝗧", callback_data="join_ch"),
            InlineKeyboardButton("📥 𝗟𝗘𝗔𝗩𝗘 𝗖𝗛𝗔𝗧", callback_data="leave_ch"),
        ],
        [
            InlineKeyboardButton("🎙️ 𝗝𝗢𝗜𝗡 𝗩𝗖", callback_data="join_vc"),
            InlineKeyboardButton("🔴 𝗟𝗘𝗔𝗩𝗘 𝗩𝗖", callback_data="leave_vc"),
        ],
        [
            InlineKeyboardButton("✋ 𝗛𝗔𝗡𝗗 𝗨𝗣 𝗩𝗖", callback_data="hand_up_vc"),
            InlineKeyboardButton("📋 𝗔𝗖𝗖𝗢𝗨𝗡𝗧𝗦 𝗟𝗜𝗦𝗧", callback_data="acc_list"),
        ],
        [
            InlineKeyboardButton("⚡ 𝗥𝗘𝗔𝗖𝗧 + 𝗩𝗜𝗘𝗪", callback_data="react_view"),
            InlineKeyboardButton("💥 𝗠𝗨𝗟𝗧𝗜 𝗥𝗘𝗔𝗖𝗧", callback_data="multi_react"),
        ],
        [InlineKeyboardButton("🗳️ 𝗔𝗨𝗧𝗢 𝗣𝗢𝗟𝗟 𝗩𝗢𝗧𝗘", callback_data="poll_vote")],
        [InlineKeyboardButton("🎯 𝗧𝗔𝗥𝗚𝗘𝗧 𝗠𝗦𝗚", callback_data="target_msg")],
        [InlineKeyboardButton("👁️ 𝗩𝗜𝗘𝗪𝗦 𝗠𝗘𝗡𝗨", callback_data="views_menu")],
    ]
    if is_owner(uid):
        rows.extend([
            [
                InlineKeyboardButton("📊 𝗥𝗘𝗙𝗥𝗘𝗦𝗛 𝗣𝗔𝗡𝗘𝗟", callback_data="refresh_panel"),
                InlineKeyboardButton("🧹 𝗖𝗟𝗘𝗔𝗥 𝗔𝗖𝗖𝗦", callback_data="clear_accs_btn"),
            ],
            [
                InlineKeyboardButton("🧪 𝗧𝗘𝗦𝗧 𝗔𝗖𝗖𝗦", callback_data="test_accs_btn"),
                InlineKeyboardButton("📈 𝗦𝗧𝗔𝗧𝗦 𝗥𝗘𝗦𝗘𝗧", callback_data="reset_stats_btn"),
            ],
            [
                InlineKeyboardButton("💾 𝗕𝗔𝗖𝗞𝗨𝗣 𝗗𝗕", callback_data="backup_db_btn"),
                InlineKeyboardButton("🗑️ 𝗥𝗘𝗠𝗢𝗩𝗘 𝗗𝗘𝗔𝗗", callback_data="remove_dead_btn"),
            ],
            [
                InlineKeyboardButton("🖼️ 𝗦𝗘𝗧 𝗤𝗥 𝗖𝗢𝗗𝗘", callback_data="set_qr_btn"),
                InlineKeyboardButton("📋 𝗨𝗦𝗘𝗥 𝗥𝗘𝗣𝗢𝗥𝗧", callback_data="owner_report_btn"),
            ],
            [
                InlineKeyboardButton("📢 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧", callback_data="owner_broadcast_btn"),
                InlineKeyboardButton("👑 𝗔𝗗𝗠𝗜𝗡 𝗔𝗖𝗖𝗘𝗦𝗦", callback_data="admin_menu"),
            ],
        ])
    return InlineKeyboardMarkup(rows)

def plans_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⚡ 𝟯𝗛𝗥𝗦 — ₹𝟯𝟵", callback_data="buy_plan:3h")],
        [InlineKeyboardButton("🔥 𝟭 𝗗𝗔𝗬 — ₹𝟵𝟵", callback_data="buy_plan:1d")],
        [InlineKeyboardButton("💎 𝟭𝟬 𝗗𝗔𝗬𝗦 — ₹𝟮𝟵𝟵", callback_data="buy_plan:10d")],
        [InlineKeyboardButton("👑 𝟯𝟬 𝗗𝗔𝗬𝗦 — ₹𝟳𝟵𝟵", callback_data="buy_plan:30d")],
        [InlineKeyboardButton("📞 𝗢𝗪𝗡𝗘𝗥 𝗖𝗢𝗡𝗧𝗔𝗖𝗧", url=f"https://t.me/{OWNER_CONTACT.lstrip('@')}")],
    ])

def get_dashboard_text(is_owner_user: bool = False, uid: int = None) -> str:
    total_acc = len(db["sessions"])
    today_jv = db["stats"]["joins_votes"]
    vc_count = len(active_vc_sessions)
    header = "**🙏 𝐍𝐀𝐌𝐀𝐒𝐓𝐄 𝐒𝐔𝐋𝐓𝐀𝐍 𝐗 𝐒𝐇𝐈𝐕𝐀𝐌!**\n" if is_owner_user else ""
    plan_line = ""
    if uid and not is_owner_user:
        exp_info = db.get("access_expiry", {}).get(str(uid))
        if exp_info:
            plan_line = f"**⏳ 𝐏𝐋𝐀𝐍 𝐋𝐄𝐅𝐓 : `{format_remaining_time(exp_info['expires_at'])}`**\n"
    return (
        f"{header}"
        f"**🔥 𝐒𝐔𝐋𝐓𝐀𝐍 𝐗 𝐒𝐇𝐈𝐕𝐀𝐌 𝐌𝟐𝐌 𝐏𝐀𝐍𝐄𝐋 🔥**\n"
        f"**━━━━━━━━━━━━━━━━━━━━━━**\n"
        f"**💀 𝐓𝐎𝐓𝐀𝐋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 : `{total_acc}`**\n"
        f"**⚡ 𝐓𝐎𝐃𝐀𝐘 𝐉𝐎𝐈𝐍𝐒/𝐕𝐎𝐓𝐄𝐒 : `{today_jv}`**\n"
        f"**🎙️ 𝐕𝐎𝐈𝐂𝐄 𝐂𝐇𝐀𝐓𝐒 : `{vc_count}`**\n"
        f"{plan_line}"
        f"**⏱️ 𝐔𝐏𝐓𝐈𝐌𝐄 : {get_uptime()}**\n"
        f"**🔴 𝐒𝐓𝐀𝐓𝐔𝐒 : `𝐎𝐍𝐋𝐈𝐍𝐄 𝟐𝟒/𝟕`**\n"
        f"**━━━━━━━━━━━━━━━━━━━━━━**"
    )

# ================= [ 𝐋𝐈𝐍𝐊 𝐏𝐀𝐑𝐒𝐄𝐑 & 𝐑𝐄-𝐉𝐎𝐈𝐍 / 𝐑𝐄𝐐𝐔𝐄𝐒𝐓 𝐋𝐎𝐆𝐈𝐂 ] =================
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

async def _find_entity_for_invite(tc: TelegramClient, invite_hash: str):
    try:
        info = await tc(CheckChatInviteRequest(hash=invite_hash))
        if isinstance(info, ChatInviteAlready):
            return info.chat
    except Exception:
        pass
    return None

async def _leave_and_wait(tc: TelegramClient, entity):
    try:
        await tc(LeaveChannelRequest(channel=entity))
        await asyncio.sleep(1.5)
    except Exception:
        pass

async def join_target_with_client(tc: TelegramClient, parsed) -> str:
    """
    Re-M2M / Left-and-Join flow:
    - Always checks if account is already joined; if so, leaves first, waits, then sends join/request.
    - If still UserAlreadyParticipantError, forces leave + retry once so request/join goes through.
    - Returns 'joined' or 'requested'.
    """
    kind, target, _ = parsed
    if kind == "invite":
        existing_chat = await _find_entity_for_invite(tc, target)
        if existing_chat is not None:
            await _leave_and_wait(tc, existing_chat)
        try:
            await tc(ImportChatInviteRequest(hash=target))
            return "joined"
        except InviteRequestSentError:
            return "requested"
        except UserAlreadyParticipantError:
            chat_retry = existing_chat or await _find_entity_for_invite(tc, target)
            if chat_retry is not None:
                await _leave_and_wait(tc, chat_retry)
            try:
                await tc(ImportChatInviteRequest(hash=target))
                return "joined"
            except InviteRequestSentError:
                return "requested"
            except UserAlreadyParticipantError:
                return "joined"

    if kind == "private_channel":
        ent = None
        try:
            ent = await tc.get_entity(target)
            await _leave_and_wait(tc, ent)
        except Exception:
            pass
        try:
            await tc(JoinChannelRequest(channel=target))
            return "joined"
        except InviteRequestSentError:
            return "requested"
        except UserAlreadyParticipantError:
            if ent is not None:
                await _leave_and_wait(tc, ent)
            try:
                await tc(JoinChannelRequest(channel=target))
                return "joined"
            except InviteRequestSentError:
                return "requested"
            except UserAlreadyParticipantError:
                return "joined"

    # Public username
    ent = None
    try:
        ent = await tc.get_entity(target)
        await _leave_and_wait(tc, ent)
    except Exception:
        pass
    try:
        await tc(JoinChannelRequest(channel=target))
        return "joined"
    except InviteRequestSentError:
        return "requested"
    except UserAlreadyParticipantError:
        if ent is not None:
            await _leave_and_wait(tc, ent)
        try:
            await tc(JoinChannelRequest(channel=target))
            return "joined"
        except InviteRequestSentError:
            return "requested"
        except UserAlreadyParticipantError:
            return "joined"

async def resolve_peer_safely(tc: TelegramClient, parsed):
    kind, target, _ = parsed
    if kind == "private_channel":
        try:
            return await tc.get_input_entity(target)
        except Exception:
            await tc.get_dialogs(limit=30)
            return await tc.get_input_entity(target)
    if kind == "invite":
        existing = await _find_entity_for_invite(tc, target)
        if existing is not None:
            return await tc.get_input_entity(existing)
        try:
            await tc(ImportChatInviteRequest(hash=target))
        except (InviteRequestSentError, UserAlreadyParticipantError):
            pass
        dialogs = await tc.get_dialogs(limit=25)
        for d in dialogs:
            if d.is_channel or d.is_group:
                return d.input_entity
        raise ValueError("𝐈𝐧𝐯𝐢𝐭𝐞 𝐜𝐡𝐚𝐭 𝐧𝐨𝐭 𝐚𝐜𝐜𝐞𝐬𝐬𝐢𝐛𝐥𝐞")
    try:
        return await tc.get_input_entity(target)
    except Exception:
        try:
            await tc(JoinChannelRequest(channel=target))
        except (InviteRequestSentError, UserAlreadyParticipantError):
            pass
        return await tc.get_input_entity(target)

async def get_group_call_obj(tc: TelegramClient, parsed):
    kind, target, _ = parsed
    if kind == "invite":
        existing = await _find_entity_for_invite(tc, target)
        if existing is not None:
            entity = existing
        else:
            try:
                await tc(ImportChatInviteRequest(hash=target))
            except (InviteRequestSentError, UserAlreadyParticipantError):
                pass
            dialogs = await tc.get_dialogs(limit=25)
            entity = next((d.entity for d in dialogs if d.is_channel or d.is_group), None)
            if entity is None:
                raise ValueError("𝐈𝐧𝐯𝐢𝐭𝐞 𝐜𝐡𝐚𝐭 𝐞𝐧𝐭𝐢𝐭𝐲 𝐧𝐨𝐭 𝐟𝐨𝐮𝐧𝐝")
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
        raise RuntimeError("𝐀𝐜𝐭𝐢𝐯𝐞 𝐕𝐂 𝐧𝐨𝐭 𝐟𝐨𝐮𝐧𝐝 𝐢𝐧 𝐜𝐡𝐚𝐭")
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

async def trigger_handup_all() -> tuple[int, int]:
    ok = fail = 0
    for entry in list(active_vc_sessions):
        if await raise_hand_for_session(entry):
            ok += 1
        else:
            fail += 1
    return ok, fail

async def vc_hold_and_handup_loop():
    while True:
        await asyncio.sleep(6)
        if not active_vc_sessions:
            continue
        for entry in list(active_vc_sessions):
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

async def auto_expiry_loop():
    while True:
        await asyncio.sleep(30)
        now = time.time()
        expired = [int(u) for u, info in list(db.get("access_expiry", {}).items()) if now >= info.get("expires_at", 0)]
        if not expired:
            continue
        for e_uid in expired:
            if is_owner(e_uid):
                db["access_expiry"].pop(str(e_uid), None)
                continue
            if e_uid in db["approved"]:
                db["approved"].remove(e_uid)
            db["access_expiry"].pop(str(e_uid), None)
            try:
                await bot.send_message(e_uid, f"**⏳ 𝐀𝐀𝐏𝐊𝐀 𝐏𝐋𝐀𝐍 𝐄𝐗𝐏𝐈𝐑𝐄 𝐇𝐎 𝐂𝐇𝐔𝐊𝐀 𝐇𝐀𝐈! {OWNER_CONTACT}**")
            except Exception:
                pass
        save_db(db)

def ensure_vc_loop_running():
    global vc_loop_task, expiry_loop_task
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    if vc_loop_task is None or vc_loop_task.done():
        vc_loop_task = loop.create_task(vc_hold_and_handup_loop())
    if expiry_loop_task is None or expiry_loop_task.done():
        expiry_loop_task = loop.create_task(auto_expiry_loop())

async def run_with_sessions(
    coro_factory,
    limit: int = None,
    delay_sec: float = 0.0,
    progress_msg=None,
    task_title: str = "𝐏𝐑𝐎𝐂𝐄𝐒𝐒𝐈𝐍𝐆",
    task_id: str = None,
    keep_connected: bool = False,
):
    results = {"ok": 0, "fail": 0, "errors": []}
    items = list(db["sessions"].items())
    if limit is not None:
        items = items[:limit]
    total = len(items)
    if task_id:
        stop_flags[task_id] = False

    for idx, (phone, s_str) in enumerate(items, start=1):
        if task_id and stop_flags.get(task_id):
            break
        if idx > 1 and delay_sec > 0:
            await asyncio.sleep(delay_sec)
        tc = await get_connected_client(phone, s_str) if keep_connected else TelegramClient(StringSession(s_str), API_ID, API_HASH)
        try:
            if not keep_connected:
                await tc.connect()
            if not await tc.is_user_authorized():
                results["fail"] += 1
                results["errors"].append(f"{phone}: unauthorized")
            else:
                await coro_factory(tc, phone)
                results["ok"] += 1
        except Exception as e:
            results["fail"] += 1
            results["errors"].append(f"{phone}: {str(e)[:80]}")
        finally:
            if not keep_connected:
                try:
                    await tc.disconnect()
                except Exception:
                    pass

        if progress_msg is not None and (idx % 2 == 0 or idx == total or idx == 1):
            pct = int((idx / max(1, total)) * 100)
            bar = "█" * int(pct / 10) + "░" * (10 - int(pct / 10))
            try:
                stop_kb = InlineKeyboardMarkup([[InlineKeyboardButton("🛑 𝗦𝗧𝗢𝗣", callback_data=f"stop_task:{task_id}")]]) if task_id else None
                await progress_msg.edit_text(
                    f"**⏳ {task_title}... ({pct}%)**\n"
                    f"**`[{bar}]` `{idx}/{total}`**\n"
                    f"**✅ 𝐏𝐀𝐒𝐒 : `{results['ok']}` | ❌ 𝐅𝐀𝐈𝐋 : `{results['fail']}`**",
                    reply_markup=stop_kb,
                )
            except Exception:
                pass
    return results

# ================= [ 𝐂𝐎𝐌𝐌𝐀𝐍𝐃𝐒 ] =================
@bot.on_message(filters.command("start") & filters.private)
async def start_cmd(client, message):
    ensure_vc_loop_running()
    if is_duplicate_message(message):
        return
    uid = message.from_user.id
    record_user_info(message.from_user)
    log_user_event(uid, "starts", 1)
    if is_owner(uid) or has_panel_access(uid):
        await message.reply_text(get_dashboard_text(is_owner(uid), uid), reply_markup=main_keyboard(uid))
    else:
        await message.reply_text(
            f"**⛔ 𝐍𝐎 𝐀𝐂𝐂𝐄𝐒𝐒! 𝐂𝐎𝐍𝐓𝐀𝐂𝐓 {OWNER_CONTACT}**\n"
            f"**━━━━━━━━━━━━━━━━━━━━━━**\n"
            f"**💎 𝐂𝐇𝐎𝐎𝐒𝐄 𝐘𝐎𝐔𝐑 𝐕𝐈𝐏 𝐏𝐋𝐀𝐍 𝐁𝐄𝐋𝐎𝐖 :**",
            reply_markup=plans_keyboard()
        )

@bot.on_message(filters.command("handup") & filters.private)
async def handup_cmd(client, message):
    if is_duplicate_message(message):
        return
    if not has_panel_access(message.from_user.id):
        return await message.reply_text(f"**⛔ 𝐍𝐎 𝐀𝐂𝐂𝐄𝐒𝐒! {OWNER_CONTACT}**")
    if not active_vc_sessions:
        return await message.reply_text("**⚠️ 𝐕𝐂 𝐌𝐄𝐈𝐍 𝐊𝐎𝐈 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 𝐀𝐂𝐓𝐈𝐕𝐄 𝐍𝐀𝐇𝐈 𝐇𝐀𝐈!**")
    ok, fail = await trigger_handup_all()
    ensure_vc_loop_running()
    await message.reply_text(f"**✋ 𝐇𝐀𝐍𝐃 𝐔𝐏 𝐀𝐂𝐓𝐈𝐕𝐄! ✅ `{ok}` | ❌ `{fail}`**")

# ================= [ 𝐂𝐀𝐋𝐋𝐁𝐀𝐂𝐊𝐒 ] =================
@bot.on_callback_query()
async def handle_callbacks(client, query):
    ensure_vc_loop_running()
    uid = query.from_user.id
    data = query.data
    await query.answer()

    if data.startswith("stop_task:"):
        stop_flags[data.split(":", 1)[1]] = True
        return await query.message.reply_text("**🛑 𝐒𝐓𝐎𝐏𝐏𝐈𝐍𝐆...**")

    if data.startswith("buy_plan:"):
        plan = PLANS.get(data.split(":", 1)[1])
        if not plan:
            return
        user_states[uid] = {"step": "await_payment_proof", "plan_key": data.split(":", 1)[1]}
        qr_id = db.get("qr_photo_id")
        cap = (
            f"**💳 {plan['label']}**\n"
            f"**━━━━━━━━━━━━━━━━━━━━━━**\n"
            f"**⏳ 𝐃𝐔𝐑𝐀𝐓𝐈𝐎𝐍 : {plan['duration_text']}**\n"
            f"**💰 𝐀𝐌𝐎𝐔𝐍𝐓 : ₹{plan['price']}**\n"
            f"**📸 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓 / 𝐔𝐓𝐑 𝐁𝐇𝐄𝐉𝐄𝐈𝐍!**"
        )
        if qr_id:
            return await query.message.reply_photo(photo=qr_id, caption=cap)
        return await query.message.reply_text(cap)

    if not has_panel_access(uid):
        return await query.message.reply_text(f"**⛔ 𝐍𝐎 𝐀𝐂𝐂𝐄𝐒𝐒! {OWNER_CONTACT}**", reply_markup=plans_keyboard())

    if data == "add_acc":
        user_states[uid] = {"step": "ask_phone"}
        return await query.message.reply_text("**📱 𝐒𝐄𝐍𝐃 𝐍𝐔𝐌𝐁𝐄𝐑 (𝐖𝐈𝐓𝐇 𝐂𝐎𝐔𝐍𝐓𝐑𝐘 𝐂𝐎𝐃𝐄):**")
    if data == "acc_list":
        if not db["sessions"]:
            return await query.message.reply_text("**📭 𝐍𝐎 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒!**")
        accs = "\n".join([f"**🔹 `{p}`**" for p in db["sessions"].keys()])
        return await query.message.reply_text(f"**📋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 ({len(db['sessions'])}):**\n{accs}")
    if data == "join_ch":
        if not db["sessions"]:
            return await query.message.reply_text("**❌ 𝐍𝐎 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒!**")
        user_states[uid] = {"step": "join_ask_link"}
        return await query.message.reply_text("**🔗 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 / 𝐆𝐑𝐎𝐔𝐏 𝐋𝐈𝐍𝐊 𝐁𝐇𝐄𝐉𝐄𝐈𝐍:**")
    if data == "leave_ch":
        if not db["sessions"]:
            return await query.message.reply_text("**❌ 𝐍𝐎 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒!**")
        user_states[uid] = {"step": "leave_link"}
        return await query.message.reply_text("**📤 𝐋𝐄𝐀𝐕𝐄 𝐋𝐈𝐍𝐊 𝐁𝐇𝐄𝐉𝐄𝐈𝐍:**")
    if data == "join_vc":
        if not db["sessions"]:
            return await query.message.reply_text("**❌ 𝐍𝐎 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒!**")
        user_states[uid] = {"step": "vc_join_link"}
        return await query.message.reply_text("**🎙️ 𝐕𝐂 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 / 𝐆𝐑𝐎𝐔𝐏 𝐋𝐈𝐍𝐊 𝐁𝐇𝐄𝐉𝐄𝐈𝐍:**")
    if data == "hand_up_vc":
        if not active_vc_sessions:
            return await query.message.reply_text("**⚠️ 𝐕𝐂 𝐌𝐄𝐈𝐍 𝐊𝐎𝐈 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 𝐀𝐂𝐓𝐈𝐕𝐄 𝐍𝐀𝐇𝐈 𝐇𝐀𝐈!**")
        ok, fail = await trigger_handup_all()
        ensure_vc_loop_running()
        return await query.message.reply_text(f"**✋ 𝐇𝐀𝐍𝐃 𝐔𝐏 𝐃𝐎𝐍𝐄! ✅ `{ok}` | ❌ `{fail}`**")
    if data == "leave_vc":
        for entry in list(active_vc_sessions):
            try:
                await entry["client"].disconnect()
            except Exception:
                pass
        active_vc_sessions.clear()
        db["stats"]["vc_active"] = 0
        save_db(db)
        return await query.message.reply_text("**🔴 𝐀𝐋𝐋 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒 𝐋𝐄𝐅𝐓 𝐕𝐂!**")
    if data in ["react_view", "multi_react"]:
        if not db["sessions"]:
            return await query.message.reply_text("**❌ 𝐍𝐎 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒!**")
        user_states[uid] = {"step": "react_link", "mode": data}
        return await query.message.reply_text("**⚡ 𝐏𝐎𝐒𝐓 𝐋𝐈𝐍𝐊 𝐁𝐇𝐄𝐉𝐄𝐈𝐍:**")
    if data == "poll_vote":
        if not db["sessions"]:
            return await query.message.reply_text("**❌ 𝐍𝐎 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒!**")
        user_states[uid] = {"step": "poll_link"}
        return await query.message.reply_text("**🗳️ 𝐏𝐎𝐋𝐋 𝐋𝐈𝐍𝐊 𝐁𝐇𝐄𝐉𝐄𝐈𝐍:**")
    if data == "views_menu":
        if not db["sessions"]:
            return await query.message.reply_text("**❌ 𝐍𝐎 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒!**")
        user_states[uid] = {"step": "views_link"}
        return await query.message.reply_text("**👁️ 𝐏𝐎𝐒𝐓 𝐋𝐈𝐍𝐊 𝐁𝐇𝐄𝐉𝐄𝐈𝐍:**")
    if data == "target_msg":
        if not db["sessions"]:
            return await query.message.reply_text("**❌ 𝐍𝐎 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒!**")
        user_states[uid] = {"step": "target_user"}
        return await query.message.reply_text("**🎯 𝐓𝐀𝐑𝐆𝐄𝐓 𝐔𝐒𝐄𝐑𝐍𝐀𝐌𝐄 𝐁𝐇𝐄𝐉𝐄𝐈𝐍:**")
    if data == "refresh_panel":
        return await query.message.edit_text(get_dashboard_text(is_owner(uid), uid), reply_markup=main_keyboard(uid))

# ================= [ 𝐈𝐍𝐏𝐔𝐓 𝐇𝐀𝐍𝐃𝐋𝐄𝐑 ] =================
@bot.on_message(filters.private & filters.text & ~filters.command(["start", "handup"]))
async def handle_all_inputs(client, message):
    if is_duplicate_message(message):
        return
    uid = message.from_user.id
    if uid not in user_states:
        return
    state = user_states[uid]
    step = state.get("step")
    text = (message.text or "").strip()

    if step == "ask_phone":
        phone = text.replace(" ", "").replace("-", "")
        if not phone.startswith("+"):
            phone = "+" + phone
        old_temp = temp_clients.pop(uid, None)
        if old_temp and old_temp.get("client"):
            try:
                await old_temp["client"].disconnect()
            except Exception:
                pass
        tc = TelegramClient(
            StringSession(),
            API_ID,
            API_HASH,
            device_model="Oppo A59 5G",
            system_version="Android 14",
            app_version="11.4.2",
        )
        try:
            await tc.connect()
            sent = await tc.send_code_request(phone)
            code_type = type(getattr(sent, "type", None)).__name__
            temp_clients[uid] = {
                "client": tc,
                "phone": phone,
                "phone_code_hash": sent.phone_code_hash,
                "sent_type": code_type,
            }
            user_states[uid] = {"step": "ask_otp"}
            await message.reply_text(f"**📩 𝐒𝐄𝐍𝐃 𝐎𝐓𝐏 (`{code_type}`):**")
        except Exception as e:
            try:
                await tc.disconnect()
            except Exception:
                pass
            user_states.pop(uid, None)
            await message.reply_text(f"**❌ 𝐎𝐓𝐏 𝐅𝐀𝐈𝐋𝐄𝐃: `{e}`**")
        return

    if step == "ask_otp":
        otp = text.replace(" ", "").replace("-", "")
        info = temp_clients.get(uid)
        if not info:
            user_states.pop(uid, None)
            return await message.reply_text("**❌ 𝐒𝐄𝐒𝐒𝐈𝐎𝐍 𝐄𝐗𝐏𝐈𝐑𝐄𝐃!**")
        tc, phone, p_hash = info["client"], info["phone"], info["phone_code_hash"]
        try:
            await tc.sign_in(phone=phone, code=otp, phone_code_hash=p_hash)
            s_str = tc.session.save()
            db["sessions"][phone] = s_str
            if phone not in db["locked_sessions"]:
                db["locked_sessions"].append(phone)
            save_db(db)
            session_pool[phone] = tc
            log_user_event(uid, "ids_added", 1, channel=f"added_by:{uid}")
            temp_clients.pop(uid, None)
            user_states.pop(uid, None)
            await message.reply_text(f"**✅ 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 `{phone}` 𝐀𝐃𝐃𝐄𝐃!**", reply_markup=main_keyboard(uid))
        except SessionPasswordNeededError:
            user_states[uid] = {"step": "ask_2fa"}
            await message.reply_text("**🔐 𝟐𝐅𝐀 𝐏𝐀𝐒𝐒𝐖𝐎𝐑𝐃 𝐁𝐇𝐄𝐉𝐄𝐈𝐍:**")
        except Exception as e:
            try:
                await tc.disconnect()
            except Exception:
                pass
            temp_clients.pop(uid, None)
            user_states.pop(uid, None)
            await message.reply_text(f"**❌ 𝐋𝐎𝐆𝐈𝐍 𝐅𝐀𝐈𝐋𝐄𝐃: `{e}`**")
        return

    if step == "ask_2fa":
        info = temp_clients.get(uid)
        if not info:
            user_states.pop(uid, None)
            return
        tc, phone = info["client"], info["phone"]
        try:
            await tc.sign_in(password=text)
            s_str = tc.session.save()
            db["sessions"][phone] = s_str
            if phone not in db["locked_sessions"]:
                db["locked_sessions"].append(phone)
            save_db(db)
            session_pool[phone] = tc
            log_user_event(uid, "ids_added", 1, channel=f"added_by:{uid}")
            temp_clients.pop(uid, None)
            user_states.pop(uid, None)
            await message.reply_text(f"**✅ 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 `{phone}` 𝐀𝐃𝐃𝐄𝐃!**", reply_markup=main_keyboard(uid))
        except Exception as e:
            try:
                await tc.disconnect()
            except Exception:
                pass
            temp_clients.pop(uid, None)
            user_states.pop(uid, None)
            await message.reply_text(f"**❌ 𝟐𝐅𝐀 𝐅𝐀𝐈𝐋𝐄𝐃: `{e}`**")
        return

    if step == "join_ask_link":
        user_states[uid] = {"step": "join_ask_minutes", "link": text}
        return await message.reply_text("**⏱️ 𝐌𝐈𝐍𝐔𝐓𝐄𝐒 𝐁𝐇𝐄𝐉𝐄𝐈𝐍 (𝐞.𝐠. `0`, `1`):**")

    if step == "join_ask_minutes":
        try:
            state["minutes"] = max(0.0, float(text))
        except ValueError:
            return await message.reply_text("**❌ 𝐕𝐀𝐋𝐈𝐃 𝐍𝐔𝐌𝐁𝐄𝐑 𝐁𝐇𝐄𝐉𝐄𝐈𝐍!**")
        state["step"] = "join_ask_count"
        return await message.reply_text(f"**🔢 𝐊𝐈𝐓𝐍𝐄 𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒? (𝐀𝐕𝐀𝐈𝐋𝐀𝐁𝐋𝐄: `{len(db['sessions'])}`):**")

    if step == "join_ask_count":
        if not text.isdigit() or int(text) <= 0:
            return await message.reply_text("**❌ 𝟏+ 𝐍𝐔𝐌𝐁𝐄𝐑 𝐁𝐇𝐄𝐉𝐄𝐈𝐍!**")
        count = min(int(text), len(db["sessions"]))
        link = state["link"]
        minutes_val = state["minutes"]
        user_states.pop(uid, None)
        delay_sec = round((minutes_val * 60.0) / count, 2) if count > 1 else 0.0
        parsed = parse_tg_link(link)
        task_id = f"join_{uid}_{int(time.time())}"
        status_msg = await message.reply_text(f"**⏳ 𝐉𝐎𝐈𝐍/𝐑𝐄𝐐𝐔𝐄𝐒𝐓 𝐒𝐓𝐀𝐑𝐓𝐈𝐍𝐆... `0/{count}`**")
        counters = {"joined": 0, "requested": 0}

        async def _join(tc, _phone):
            status = await join_target_with_client(tc, parsed)
            counters[status] = counters.get(status, 0) + 1

        res = await run_with_sessions(
            _join, limit=count, delay_sec=delay_sec,
            progress_msg=status_msg, task_title="𝐉𝐎𝐈𝐍/𝐑𝐄𝐐𝐔𝐄𝐒𝐓", task_id=task_id
        )
        db["stats"]["joins_votes"] += res["ok"]
        log_user_event(uid, "requests_sent", res["ok"], channel=link)
        save_db(db)
        err_preview = ("\n" + "\n".join(res["errors"][:3])) if res["errors"] else ""
        await status_msg.edit_text(
            f"**✅ 𝐃𝐎𝐍𝐄!**\n"
            f"**🟢 𝐉𝐎𝐈𝐍𝐄𝐃: `{counters['joined']}` | 📩 𝐑𝐄𝐐𝐔𝐄𝐒𝐓𝐄𝐃: `{counters['requested']}` | ❌ 𝐅𝐀𝐈𝐋: `{res['fail']}`**{err_preview}"
        )
        return

    if step == "leave_link":
        user_states.pop(uid, None)
        parsed = parse_tg_link(text)
        status_msg = await message.reply_text("**⏳ 𝐋𝐄𝐀𝐕𝐈𝐍𝐆...**")
        async def _leave(tc, _phone):
            peer = await resolve_peer_safely(tc, parsed)
            await tc(LeaveChannelRequest(channel=peer))
        res = await run_with_sessions(_leave, progress_msg=status_msg, task_title="𝐋𝐄𝐀𝐕𝐄")
        await status_msg.edit_text(f"**📥 𝐋𝐄𝐀𝐕𝐄 𝐃𝐎𝐍𝐄! ✅ `{res['ok']}` | ❌ `{res['fail']}`**")
        return

    if step == "vc_join_link":
        user_states.pop(uid, None)
        parsed = parse_tg_link(text)
        task_id = f"vc_{uid}_{int(time.time())}"
        stop_flags[task_id] = False
        status_msg = await message.reply_text("**🎙️ 𝐉𝐎𝐈𝐍𝐈𝐍𝐆 𝐕𝐂 + 𝐇𝐀𝐍𝐃 𝐔𝐏...**")
        ok_cnt = fail_cnt = hand_ok = 0
        errors = []

        for idx, (phone, s_str) in enumerate(list(db["sessions"].items()), start=1):
            if stop_flags.get(task_id):
                break
            tc = await get_connected_client(phone, s_str)
            try:
                if not await tc.is_user_authorized():
                    fail_cnt += 1
                    errors.append(f"{phone}: unauthorized")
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
                entry = {"phone": phone, "client": tc, "call": call_obj, "peer": me_peer}
                if not any(e["phone"] == phone and e["call"].id == call_obj.id for e in active_vc_sessions):
                    active_vc_sessions.append(entry)
                ok_cnt += 1
                if await raise_hand_for_session(entry):
                    hand_ok += 1
            except Exception as e:
                fail_cnt += 1
                errors.append(f"{phone}: {str(e)[:80]}")
            await asyncio.sleep(1.0)
            try:
                await status_msg.edit_text(
                    f"**🎙️ 𝐕𝐂 (`{idx}/{len(db['sessions'])}`) ✅ `{ok_cnt}` | ✋ `{hand_ok}` | ❌ `{fail_cnt}`**"
                )
            except Exception:
                pass

        if active_vc_sessions:
            ensure_vc_loop_running()
        db["stats"]["vc_active"] = len(active_vc_sessions)
        save_db(db)
        err_preview = ("\n" + "\n".join(errors[:3])) if errors else ""
        await status_msg.edit_text(
            f"**🎙️ 𝐕𝐂 𝐑𝐄𝐒𝐔𝐋𝐓: ✅ `{ok_cnt}` | ✋ `{hand_ok}` | ❌ `{fail_cnt}`**{err_preview}"
        )
        return

    if step == "react_link":
        mode = state.get("mode", "react_view")
        user_states.pop(uid, None)
        parsed = parse_tg_link(text)
        _, _, msg_id = parsed
        if not msg_id:
            return await message.reply_text("**❌ 𝐌𝐒𝐆 𝐈𝐃 𝐌𝐈𝐒𝐒𝐈𝐍𝐆!**")
        status_msg = await message.reply_text("**⚡ 𝐑𝐄𝐀𝐂𝐓𝐈𝐍𝐆...**")
        async def _react(tc, _phone):
            peer = await resolve_peer_safely(tc, parsed)
            try:
                await tc(GetMessagesViewsRequest(peer=peer, id=[msg_id], increment=True))
            except Exception:
                pass
            emojis = ["🔥", "❤️", "⚡", "👍", "🎉"] if mode == "multi_react" else ["🔥"]
            for em in emojis:
                try:
                    await tc(SendReactionRequest(peer=peer, msg_id=msg_id, reaction=[ReactionEmoji(emoticon=em)], big=True))
                    await asyncio.sleep(0.2)
                except Exception:
                    pass
        res = await run_with_sessions(_react, progress_msg=status_msg, task_title="𝐑𝐄𝐀𝐂𝐓")
        await status_msg.edit_text(f"**⚡ 𝐑𝐄𝐀𝐂𝐓 𝐃𝐎𝐍𝐄! ✅ `{res['ok']}` | ❌ `{res['fail']}`**")
        return

def build_vote_owner_report(vote_link: str, voter_uid: int, votes_used: int, vote_ok: int, vote_fail: int) -> str:
    known = db.get("known_users", {})
    logs = db.get("user_logs", {})
    all_uids = sorted(set(list(known.keys()) + list(logs.keys()) + [str(x) for x in get_owner_list()]))
    added_lines = []
    no_add_lines = []
    for u_str in all_uids:
        info = known.get(u_str, {})
        uname = info.get("username", "No Username")
        name = info.get("name", "User")
        u_log = logs.get(u_str, {})
        ids_cnt = int(u_log.get("ids_added", 0))
        tag = f"{name} ({uname}) [`{u_str}`]"
        if ids_cnt > 0:
            added_lines.append(f"**• {tag} : `{ids_cnt}` ID**")
        else:
            no_add_lines.append(f"**• {tag}**")
    voter_info = known.get(str(voter_uid), {})
    voter_tag = f"{voter_info.get('name', 'User')} ({voter_info.get('username', 'No Username')}) [`{voter_uid}`]"
    added_txt = "\n".join(added_lines) if added_lines else "**• None**"
    no_add_txt = "\n".join(no_add_lines) if no_add_lines else "**• None**"
    return (
        f"**🗳️ 𝐕𝐎𝐓𝐄 𝐒𝐓𝐀𝐑𝐓𝐄𝐃 — 𝐎𝐖𝐍𝐄𝐑 𝐑𝐄𝐏𝐎𝐑𝐓**\n"
        f"**━━━━━━━━━━━━━━━━━━━━━━**\n"
        f"**🔗 𝐏𝐎𝐋𝐋 : `{vote_link}`**\n"
        f"**⚡ 𝐕𝐎𝐓𝐄 𝐔𝐒𝐄𝐃 𝐁𝐘 : {voter_tag}**\n"
        f"**📊 𝐕𝐎𝐓𝐄𝐒 𝐔𝐒𝐄𝐃 : `{votes_used}` (✅ `{vote_ok}` | ❌ `{vote_fail}`)**\n"
        f"**━━━━━━━━━━━━━━━━━━━━━━**\n"
        f"**✅ 𝐊𝐈𝐒𝐍𝐄 𝐊𝐈𝐓𝐍𝐀 𝐈𝐃 𝐀𝐃𝐃 𝐊𝐈𝐘𝐀 :**\n{added_txt}\n"
        f"**━━━━━━━━━━━━━━━━━━━━━━**\n"
        f"**❌ 𝐊𝐈𝐒𝐍𝐄 𝐈𝐃 𝐀𝐃𝐃 𝐍𝐀𝐇𝐈 𝐊𝐈𝐘𝐀 :**\n{no_add_txt}"
    )

    if step == "poll_link":
        user_states.pop(uid, None)
        parsed = parse_tg_link(text)
        _, _, msg_id = parsed
        if not msg_id:
            return await message.reply_text("**❌ 𝐌𝐒𝐆 𝐈𝐃 𝐌𝐈𝐒𝐒𝐈𝐍𝐆!**")
        status_msg = await message.reply_text("**🗳️ 𝐕𝐎𝐓𝐈𝐍𝐆...**")
        async def _vote(tc, _phone):
            peer = await resolve_peer_safely(tc, parsed)
            res_poll = await tc(GetPollResultsRequest(peer=peer, msg_id=msg_id))
            opts = getattr(res_poll.poll, "answers", []) if getattr(res_poll, "poll", None) else []
            if opts:
                await tc(SendVoteRequest(peer=peer, msg_id=msg_id, options=[opts[0].option]))
        res = await run_with_sessions(_vote, progress_msg=status_msg, task_title="𝐏𝐎𝐋𝐋")
        db["stats"]["joins_votes"] += res["ok"]
        log_user_event(uid, "votes_used", res["ok"], channel=text)
        save_db(db)
        await status_msg.edit_text(f"**🗳️ 𝐕𝐎𝐓𝐄 𝐃𝐎𝐍𝐄! ✅ `{res['ok']}` | ❌ `{res['fail']}`**")
        report_txt = build_vote_owner_report(text, uid, len(db["sessions"]), res["ok"], res["fail"])
        await notify_owners(client, report_txt)
        return

    if step == "views_link":
        user_states.pop(uid, None)
        parsed = parse_tg_link(text)
        _, _, msg_id = parsed
        if not msg_id:
            return await message.reply_text("**❌ 𝐌𝐒𝐆 𝐈𝐃 𝐌𝐈𝐒𝐒𝐈𝐍𝐆!**")
        status_msg = await message.reply_text("**👁️ 𝐕𝐈𝐄𝐖𝐈𝐍𝐆...**")
        async def _views(tc, _phone):
            peer = await resolve_peer_safely(tc, parsed)
            await tc(GetMessagesViewsRequest(peer=peer, id=[msg_id], increment=True))
        res = await run_with_sessions(_views, progress_msg=status_msg, task_title="𝐕𝐈𝐄𝐖𝐒")
        await status_msg.edit_text(f"**👁️ 𝐕𝐈𝐄𝐖𝐒 𝐃𝐎𝐍𝐄! ✅ `{res['ok']}` | ❌ `{res['fail']}`**")
        return

    if step == "target_user":
        state["target"] = text.lstrip("@")
        state["step"] = "target_text"
        return await message.reply_text("**✉️ 𝐌𝐄𝐒𝐒𝐀𝐆𝐄 𝐓𝐄𝐗𝐓 𝐁𝐇𝐄𝐉𝐄𝐈𝐍:**")

    if step == "target_text":
        target = state.get("target")
        user_states.pop(uid, None)
        status_msg = await message.reply_text("**🎯 𝐒𝐄𝐍𝐃𝐈𝐍𝐆...**")
        async def _send(tc, _phone):
            await tc.send_message(target, text)
        res = await run_with_sessions(_send, progress_msg=status_msg, task_title="𝐓𝐀𝐑𝐆𝐄𝐓")
        await status_msg.edit_text(f"**🎯 𝐒𝐄𝐍𝐓! ✅ `{res['ok']}` | ❌ `{res['fail']}`**")

if __name__ == "__main__":
    print("🔥 𝐒𝐔𝐋𝐓𝐀𝐍 𝐗 𝐒𝐇𝐈𝐕𝐀𝐌 𝐌𝟐𝐌 𝐁𝐎𝐓 𝐑𝐔𝐍𝐍𝐈𝐍𝐆... 🔥")
    bot.run()
