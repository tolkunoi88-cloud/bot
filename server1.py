from flask import Flask
import threading
import telebot
from telebot import types
import json
import os
import time
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import threading

episode_lock = threading.Lock()

app = Flask(__name__)

@app.route("/", methods=["GET"])
def home():
    return "salom bot ishlayapti", 200

# ======================================
# BOT
BOT_TOKEN = "8592756622:AAHE2NbkGCDRvhVZ2Hmr69ol6Suy6XXdX1o"

# Admin ID - o'zgartiring
ADMIN_ID = "6568977307"

def get_admin_ids() -> list:
    """Admin IDs ro'yxatini olish (fayldan va kod ichidan)"""
    admin_ids = [int(ADMIN_ID), 8201154770]  # Asosiy adminlar
    if os.path.exists("admin/admins.txt"):
        try:
            with open("admin/admins.txt", 'r', encoding='utf-8') as f:
                extra_admins = [int(ad.strip()) for ad in f.read().strip().split('\n') if ad.strip().isdigit()]
                admin_ids.extend(extra_admins)
        except:
            pass
    return list(set(admin_ids))  # Duplikatlarni olib tashlash

def is_admin(user_id: int) -> bool:
    """Foydalanuvchi admin ekanligini tekshirish"""
    return user_id in get_admin_ids()
# ======================================
# Botni kodlari

# Global ADMIN_IDS (backward compatibility uchun) - bu har safar yangilanadi
def refresh_admin_ids():
    """Admin IDs ro'yxatini yangilash"""
    global ADMIN_IDS
    ADMIN_IDS = get_admin_ids()

# Dastlabki yuklash
refresh_admin_ids()

# Bot yaratish
bot = telebot.TeleBot(BOT_TOKEN)

# Ma'lumotlar saqlash uchun fayllar
DATA_DIR = "data"
ANIMES_FILE = os.path.join(DATA_DIR, "animes.json")
USERS_FILE = os.path.join(DATA_DIR, "users.json")
EPISODES_FILE = os.path.join(DATA_DIR, "episodes.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
STEPS_FILE = os.path.join(DATA_DIR, "steps.json")
CHANNELS_FILE = os.path.join(DATA_DIR, "channels.json")
SOCIAL_FILE = os.path.join(DATA_DIR, "social.json")
REQUEST_CHANNELS_FILE = os.path.join(DATA_DIR, "request_channels.json")

# Papkalarni yaratish
for directory in [DATA_DIR, "admin", "matn", "tugma", "step"]:
    os.makedirs(directory, exist_ok=True)

# Default settings
DEFAULT_SETTINGS = {
    "bot_status": "Yoqilgan",
    "content_protect": "false",
    "studio_name": "@username",
    "valyuta": "so'm",
    "vip_price": 25000,
    "anime_channel": "@username",
    "instagram": "",
    "youtube": "",
    "webapp_url": "",
    "webapp_status": "off"
}

# Keylar
DEFAULT_KEYS = {
    "key1": "🔎 Anime izlash",
    "key2": "💎 VIP",
    "key3": "💰 Hisobim",
    "key4": "➕ Pul kiritish",
    "key5": "📚 Qo'llanma",
    "key6": "💵 Reklama va Homiylik"
}

# ============== UTILITY FUNCTIONS ==============

def load_json(filename: str, default: dict = None) -> dict:
    """JSON faylni yuklash"""
    if default is None:
        default = {}
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return default
    return default

def save_json(filename: str, data: dict):
    """JSON faylga saqlash"""
    os.makedirs(os.path.dirname(filename), exist_ok=True) if os.path.dirname(filename) else None
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_settings() -> dict:
    """Sozlamalarni olish"""
    settings = load_json(SETTINGS_FILE, DEFAULT_SETTINGS)
    # Eski fayllardan sozlamalarni o'qish
    if os.path.exists("admin/valyuta.txt"):
        settings["valyuta"] = open("admin/valyuta.txt", 'r', encoding='utf-8').read().strip() or "so'm"
    if os.path.exists("admin/vip.txt"):
        try:
            settings["vip_price"] = int(open("admin/vip.txt", 'r', encoding='utf-8').read().strip() or "25000")
        except:
            settings["vip_price"] = 25000
    if os.path.exists("admin/holat.txt"):
        settings["bot_status"] = open("admin/holat.txt", 'r', encoding='utf-8').read().strip() or "Yoqilgan"
    if os.path.exists("tizim/content.txt"):
        settings["content_protect"] = open("tizim/content.txt", 'r', encoding='utf-8').read().strip() or "false"
    return settings

def save_settings(settings: dict):
    """Sozlamalarni saqlash"""
    save_json(SETTINGS_FILE, settings)
    # Eski fayllarga ham saqlash
    os.makedirs("admin", exist_ok=True)
    os.makedirs("tizim", exist_ok=True)
    with open("admin/valyuta.txt", 'w', encoding='utf-8') as f:
        f.write(settings.get("valyuta", "so'm"))
    with open("admin/vip.txt", 'w', encoding='utf-8') as f:
        f.write(str(settings.get("vip_price", 25000)))
    with open("admin/holat.txt", 'w', encoding='utf-8') as f:
        f.write(settings.get("bot_status", "Yoqilgan"))
    with open("tizim/content.txt", 'w', encoding='utf-8') as f:
        f.write(settings.get("content_protect", "false"))

def get_step(user_id: int) -> str:
    """Foydalanuvchi stepini olish"""
    steps = load_json(STEPS_FILE, {})
    return steps.get(str(user_id), "")

def set_step(user_id: int, step: str):
    """Foydalanuvchi stepini saqlash"""
    steps = load_json(STEPS_FILE, {})
    steps[str(user_id)] = step
    save_json(STEPS_FILE, steps)

def clear_step(user_id: int):
    """Foydalanuvchi stepini tozalash"""
    steps = load_json(STEPS_FILE, {})
    if str(user_id) in steps:
        del steps[str(user_id)]
        save_json(STEPS_FILE, steps)

def get_users() -> dict:
    """Foydalanuvchilarni olish"""
    data = load_json(USERS_FILE, {})
    # Agar list bo'lsa, dictga o'zgartirish
    if isinstance(data, list):
        users_dict = {}
        for user in data:
            user_id_str = str(user.get("user_id", ""))
            if user_id_str:
                users_dict[user_id_str] = user
        # Dict formatida qayta saqlash
        if users_dict:
            save_json(USERS_FILE, users_dict)
        return users_dict
    return data if isinstance(data, dict) else {}

def save_users(users: dict):
    """Foydalanuvchilarni saqlash"""
    save_json(USERS_FILE, users)

def get_user(user_id: int) -> dict:
    """Bitta foydalanuvchini olish"""
    users = get_users()
    if not isinstance(users, dict):
        users = {}
    
    user_id_str = str(user_id)
    if user_id_str not in users:
        # Yangi foydalanuvchi yaratish
        users[user_id_str] = {
            "user_id": user_id,
            "status": "Oddiy",
            "balance": 0,
            "balance2": 0,
            "referrals": 0,
            "ban": "unban",
            "vip_days": 0,
            "vip_date": "",
            "vip_end": "",
            "reg_date": datetime.now().strftime("%d.%m.%Y"),
            "refid": 0,
            "sana": datetime.now().strftime("%d.%m.%Y")
        }
        save_users(users)
    else:
        # Mavjud foydalanuvchining maydonlarini to'ldirish (eski format bilan muvofiqlashtirish)
        user = users[user_id_str]
        defaults = {
            "balance": 0,
            "balance2": 0,
            "referrals": 0,
            "ban": "unban",
            "vip_days": 0,
            "vip_date": "",
            "vip_end": "",
            "reg_date": user.get("sana", datetime.now().strftime("%d.%m.%Y")),
            "refid": user.get("refid", 0)
        }
        for key, value in defaults.items():
            if key not in user:
                user[key] = value
        users[user_id_str] = user
        save_users(users)
    
    return users[user_id_str]

def update_user(user_id: int, data: dict):
    """Foydalanuvchi ma'lumotlarini yangilash"""
    users = get_users()
    user_id_str = str(user_id)
    if user_id_str not in users:
        get_user(user_id)  # Yangi foydalanuvchi yaratish
        users = get_users()
    users[user_id_str].update(data)
    save_users(users)

def get_animes() -> dict:
    """Animelarni olish"""
    return load_json(ANIMES_FILE, {})

def save_animes(animes: dict):
    """Animelarni saqlash"""
    save_json(ANIMES_FILE, animes)

def get_anime(anime_id: int) -> Optional[dict]:
    """Bitta animeni olish"""
    animes = get_animes()
    return animes.get(str(anime_id))

def add_anime(data: dict) -> int:
    """Yangi anime qo'shish"""
    animes = get_animes()
    anime_id = 1
    if animes:
        anime_id = max([int(k) for k in animes.keys()]) + 1
    data["id"] = anime_id
    data["search_count"] = 0
    data["date"] = datetime.now().strftime("%H:%M %d.%m.%Y")
    animes[str(anime_id)] = data
    save_animes(animes)
    return anime_id

def update_anime(anime_id: int, data: dict):
    """Anime ma'lumotlarini yangilash"""
    animes = get_animes()
    if str(anime_id) in animes:
        animes[str(anime_id)].update(data)
        save_animes(animes)

def delete_anime(anime_id: int):
    """Animni o'chirish"""
    animes = get_animes()
    if str(anime_id) in animes:
        del animes[str(anime_id)]
        save_animes(animes)
    # Epizodlarni ham o'chirish
    episodes = get_episodes()
    episodes = {k: v for k, v in episodes.items() if v.get("anime_id") != anime_id}
    save_episodes(episodes)

def get_episodes() -> dict:
    """Epizodlarni olish"""
    return load_json(EPISODES_FILE, {})

def save_episodes(episodes: dict):
    """Epizodlarni saqlash"""
    save_json(EPISODES_FILE, episodes)

def get_episode(episode_id: int) -> Optional[dict]:
    """Bitta epizodni olish"""
    episodes = get_episodes()
    return episodes.get(str(episode_id))

def get_anime_episodes(anime_id: int) -> List[dict]:
    """Animening barcha epizodlarini olish"""
    episodes = get_episodes()
    return [v for k, v in episodes.items() if v.get("anime_id") == anime_id]

def add_episode(anime_id: int, file_id: str, episode_num: int) -> int:
    """Yangi epizod qo'shish"""
    episodes = get_episodes()
    episode_id = 1
    if episodes:
        episode_id = max([int(k) for k in episodes.keys()]) + 1
    episodes[str(episode_id)] = {
        "id": episode_id,
        "anime_id": anime_id,
        "file_id": file_id,
        "episode": episode_num,
        "date": datetime.now().strftime("%H:%M:%S %d.%m.%Y")
    }
    save_episodes(episodes)
    return episode_id

def remove_emoji(text: str) -> str:
    """Emojilarni olib tashlash"""
    emoji_pattern = re.compile("["
        u"\U0001F600-\U0001F64F"  # emoticons
        u"\U0001F300-\U0001F5FF"  # symbols & pictographs
        u"\U0001F680-\U0001F6FF"  # transport & map
        u"\U0001F1E0-\U0001F1FF"  # flags
        u"\U00002702-\U000027B0"
        u"\U000024C2-\U0001F251"
        "]+", flags=re.UNICODE)
    return emoji_pattern.sub(r'', text)

# ============== KEYBOARDS ==============

def get_menu_keyboard(is_admin: bool = False):
    """Asosiy menu klaviaturasi"""
    settings = get_settings()
    key1 = get_key("key1")
    key2 = get_key("key2")
    key3 = get_key("key3")
    key4 = get_key("key4")
    key5 = get_key("key5")
    key6 = get_key("key6")
    
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.row(types.KeyboardButton(key1))
    keyboard.row(types.KeyboardButton(key2), types.KeyboardButton(key3))
    keyboard.row(types.KeyboardButton(key4), types.KeyboardButton(key5))
    keyboard.row(types.KeyboardButton(key6), types.KeyboardButton("👨‍💻 Dasturchi"))
    if is_admin:
        keyboard.row(types.KeyboardButton("🗄 Boshqarish"))
    return keyboard

def get_admin_panel_keyboard():
    """Admin panel klaviaturasi"""
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.row(types.KeyboardButton("*️⃣ Birlamchi sozlamalar"))
    keyboard.row(types.KeyboardButton("📊 Statistika"), types.KeyboardButton("✉ Xabar Yuborish"))
    keyboard.row(types.KeyboardButton("📬 Post tayyorlash"))
    keyboard.row(types.KeyboardButton("🎥 Animelar sozlash"), types.KeyboardButton("💳 Hamyonlar"))
    keyboard.row(types.KeyboardButton("🔎 Foydalanuvchini boshqarish"))
    keyboard.row(types.KeyboardButton("📢 Kanallar"), types.KeyboardButton("🎛 Tugmalar"), types.KeyboardButton("📃 Matnlar"))
    keyboard.row(types.KeyboardButton("📋 Adminlar"), types.KeyboardButton("🤖 Bot holati"))
    keyboard.row(types.KeyboardButton("◀️ Orqaga"))
    return keyboard

def get_back_keyboard():
    """Orqaga tugmasi"""
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.row(types.KeyboardButton("◀️ Orqaga"))
    return keyboard

def get_key(key_name: str) -> str:
    """Tugma matnini olish"""
    if os.path.exists(f"tugma/{key_name}.txt"):
        return open(f"tugma/{key_name}.txt", 'r', encoding='utf-8').read().strip()
    return DEFAULT_KEYS.get(key_name, "")

# ============== CHANNEL CHECKING ==============

def generate_channel_url(channel: str) -> str:
    """Kanal linkini generatsiya qilish"""
    if channel.startswith("@"):
        return f"https://t.me/{channel.replace('@', '')}"
    elif channel.startswith("-100"):
        return f"https://t.me/c/{channel.replace('-100', '')}/1" # Private channel link (usually invite link is better but fallback)
    else:
        return f"https://t.me/c/{channel}/1"

def check_channel_subscription(user_id: int, channel_id: str = None) -> bool:
    """Kanalga obuna bo'lganligini tekshirish"""
    try:
        if channel_id:
            member = bot.get_chat_member(channel_id, user_id)
            return member.status in ['member', 'administrator', 'creator']
        return True  # Agar kanal ko'rsatilmagan bo'lsa, True qaytaradi
    except:
        return False

def get_channels_data() -> dict:
    """Kanallar ma'lumotlarini olish"""
    return load_json(CHANNELS_FILE, {
        "normal_channels": [],  # Oddiy majburiy obuna kanallari
        "request_channels": []  # Zayafka kanallari
    })

def save_channels_data(data: dict):
    """Kanallar ma'lumotlarini saqlash"""
    save_json(CHANNELS_FILE, data)

def get_social_data() -> dict:
    """Ijtimoiy tarmoq ma'lumotlarini olish"""
    data = load_json(SOCIAL_FILE, {
        "instagram": "",
        "youtube": ""
    })
    # Eski fayllardan o'qish
    if os.path.exists("admin/instagram.txt"):
        data["instagram"] = open("admin/instagram.txt", 'r', encoding='utf-8').read().strip()
    if os.path.exists("admin/youtube.txt"):
        data["youtube"] = open("admin/youtube.txt", 'r', encoding='utf-8').read().strip()
    return data

def save_social_data(data: dict):
    """Ijtimoiy tarmoq ma'lumotlarini saqlash"""
    save_json(SOCIAL_FILE, data)
    os.makedirs("admin", exist_ok=True)
    with open("admin/instagram.txt", 'w', encoding='utf-8') as f:
        f.write(data.get("instagram", ""))
    with open("admin/youtube.txt", 'w', encoding='utf-8') as f:
        f.write(data.get("youtube", ""))

def get_request_channels_data() -> dict:
    """Zayafka kanallar ma'lumotlarini olish (yuborilgan zayafkalar ro'yxati)"""
    return load_json(REQUEST_CHANNELS_FILE, {})

def save_request_channels_data(data: dict):
    """Zayafka kanallar ma'lumotlarini saqlash"""
    save_json(REQUEST_CHANNELS_FILE, data)

def check_request_sent(user_id: int, channel_id: str) -> bool:
    """Foydalanuvchi zayafka yuborganligini tekshirish"""
    requests = get_request_channels_data()
    
    # Rozilik uchun har xil formatlarni tekshirish
    keys_to_check = [
        f"{user_id}_{channel_id}",
        f"{user_id}_{-100}{channel_id}", # Agar oldida -100 yo'q bo'lsa
        f"{user_id}_{channel_id.replace('-100', '')}" # Agar oldida -100 bo'lsa
    ]
    
    for key in keys_to_check:
        if requests.get(key, False):
            return True
            
    return False

def mark_request_sent(user_id: int, channel_id: str):
    """Zayafka yuborilganini belgilash"""
    requests = get_request_channels_data()
    key = f"{user_id}_{channel_id}"
    requests[key] = True
    save_request_channels_data(requests)

def joinchat(user_id: int, callback_key: str = None) -> Tuple[bool, Optional[dict]]:
    """Majburiy obunani tekshirish
    
    Returns:
        Tuple[bool, Optional[dict]]: (obuna holati, agar obuna bo'lmasa tugmalar)
    """
    user = get_user(user_id)
    if user.get("status") == "VIP":
        return True, None
    
    channels_data = get_channels_data()
    normal_channels = channels_data.get("normal_channels", [])
    request_channels = channels_data.get("request_channels", [])
    social_data = get_social_data()
    
    # Agar hech qanday kanal qo'shilmagan bo'lsa
    if not normal_channels and not request_channels:
        return True, None
    
    buttons = []
    no_subs = 0
    
    # Oddiy kanallarni tekshirish
    for channel in normal_channels:
        try:
            # Kanal ID yoki username bilan ishlash
            if channel.startswith("-100"):
                # ID bilan
                member = bot.get_chat_member(int(channel), user_id)
            elif channel.startswith("@"):
                # Username bilan
                member = bot.get_chat_member(channel, user_id)
            else:
                # ID sifatida sinab ko'ramiz
                try:
                    member = bot.get_chat_member(int(channel), user_id)
                except:
                    member = bot.get_chat_member(f"@{channel}", user_id)
            
            if member.status not in ['member', 'administrator', 'creator']:
                no_subs += 1
                try:
                    if channel.startswith("-100"):
                        chat_info = bot.get_chat(int(channel))
                    elif channel.startswith("@"):
                        chat_info = bot.get_chat(channel)
                    else:
                        try:
                            chat_info = bot.get_chat(int(channel))
                        except:
                            chat_info = bot.get_chat(f"@{channel}")
                    
                    channel_title = chat_info.title if hasattr(chat_info, 'title') else channel
                    
                    # Havolani yaratish
                    channel_url = generate_channel_url(channel)
                    
                    buttons.append([types.InlineKeyboardButton(
                        f"❌ {channel_title}",
                        url=channel_url
                    )])
                except Exception as e2:
                    print(f"Kanal ma'lumotlarini olishda xatolik {channel}: {e2}")
                    buttons.append([types.InlineKeyboardButton(
                        f"❌ {channel}",
                        url=generate_channel_url(channel)
                    )])
            else:
                # Obuna bo'lingan
                 try:
                    if channel.startswith("-100"):
                        chat_info = bot.get_chat(int(channel))
                    elif channel.startswith("@"):
                        chat_info = bot.get_chat(channel)
                    else:
                        try:
                            chat_info = bot.get_chat(int(channel))
                        except:
                            chat_info = bot.get_chat(f"@{channel}")
                            
                    channel_title = chat_info.title if hasattr(chat_info, 'title') else channel
                    channel_url = generate_channel_url(channel)
                    
                    buttons.append([types.InlineKeyboardButton(
                        f"✅ {channel_title}",
                        url=channel_url
                    )])
                 except:
                     buttons.append([types.InlineKeyboardButton(
                        f"✅ {channel}",
                        url=generate_channel_url(channel)
                    )])
        except Exception as e:
            print(f"Kanal tekshirishda xatolik {channel}: {e}")
            # Xatolik bo'lsa ham tugmani qo'shamiz (majburiy deb)
            no_subs += 1
            buttons.append([types.InlineKeyboardButton(
                f"❌ {channel}",
                url=generate_channel_url(channel)
            )])
    
    # Zayafka kanallarni tekshirish
    for channel_info in request_channels:
        channel_id = channel_info.get("channel_id", "")
        channel_link = channel_info.get("channel_link", "")
        
        # Zayafka yuborilganini tekshirish - agar yuborilgan bo'lsa, obuna bo'lgan deb hisoblanadi
        is_sub = False
        try:
            # Avval a'zolikni tekshirish (agar qabul qilingan bo'lsa)
            member = bot.get_chat_member(channel_id, user_id)
            if member.status in ['member', 'administrator', 'creator']:
                is_sub = True
        except:
            pass
            
        if not is_sub and not check_request_sent(user_id, channel_id):
            no_subs += 1
            # Zayafka yuborish uchun tugma
            btn_text = f"📨 So'rov yuborish"
            if channel_link:
                url = channel_link
            else:
                url = f"https://t.me/{bot_username}?start=joinreq_{channel_id}"
            buttons.append([types.InlineKeyboardButton(btn_text, url=url)])
        else:
            # Obuna bo'lingan yoki so'rov yuborilgan
            btn_text = f"✅ Kanal (Tasdiqlandi)"
            if channel_link:
                url = channel_link
            else:
                url = f"https://t.me/{bot_username}"
            buttons.append([types.InlineKeyboardButton(btn_text, url=url)])
    
    # Ijtimoiy tarmoq qo'shish (agar mavjud bo'lsa) - obuna tekshirish shart emas
    
    # Ijtimoiy tarmoq qo'shish (agar mavjud bo'lsa)
    if social_data.get("instagram"):
        buttons.append([types.InlineKeyboardButton(
            "📸 Instagram",
            url=social_data["instagram"]
        )])
    
    if social_data.get("youtube"):
        buttons.append([types.InlineKeyboardButton(
            "📺 YouTube",
            url=social_data["youtube"]
        )])
    
    if no_subs > 0:
        callback_data = f"check_sub={callback_key}" if callback_key else "check_sub"
        buttons.append([types.InlineKeyboardButton(
            "✅ Tekshirish",
            callback_data=callback_data
        )])
        
        keyboard = types.InlineKeyboardMarkup(buttons)
        return False, {"text": "<b>Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling yoki so'rov yuboring❗️</b>", 
                      "reply_markup": keyboard}
    
    return True, None

# ============== MESSAGE HANDLERS ==============

@bot.message_handler(commands=['start'])
def handle_start(message: types.Message):
    """Start buyrug'i"""
    user_id = message.from_user.id
    cid = message.chat.id
    name = message.from_user.first_name
    
    # Foydalanuvchini ro'yxatga qo'shish
    get_user(user_id)
    
    # Start parametrini tekshirish
    if len(message.text.split()) > 1:
        param = message.text.split()[1]
        if param.startswith("joinreq_"):
            # Zayafka kanal uchun
            channel_id = param.replace("joinreq_", "")
            mark_request_sent(user_id, channel_id)
            bot.reply_to(message, "✅ <b>So'rovingiz qabul qilindi!</b>\n\nBotdan foydalanish mumkin.", 
                        parse_mode='HTML')
            return
        elif param.isdigit():
            show_anime(cid, int(param), user_id)
            return
    
    # Start matnini olish
    start_text = get_start_text(name, user_id)
    is_admin_user = is_admin(user_id)
    
    settings = get_settings()
    if settings.get("bot_status") == "O'chirilgan" and not is_admin_user:
        bot.reply_to(message, "⛔️ <b>Bot vaqtinchalik o'chirilgan!</b>\n\n<i>Botda ta'mirlash ishlari olib borilayotgan bo'lishi mumkin!</i>", 
                    parse_mode='HTML')
        return
    
    # Majburiy obunani tekshirish
    can_use, sub_message = joinchat(user_id)
    if not can_use:
        bot.reply_to(message, sub_message["text"], reply_markup=sub_message["reply_markup"], parse_mode='HTML')
        return
    
    bot.reply_to(message, start_text, reply_markup=get_menu_keyboard(is_admin_user), parse_mode='HTML')
    clear_step(user_id)

def get_start_text(name: str, user_id: int) -> str:
    """Start matnini olish"""
    if os.path.exists("matn/start.txt"):
        text = open("matn/start.txt", 'r', encoding='utf-8').read()
        text = text.replace("%first%", name)
        text = text.replace("%id%", str(user_id))
        text = text.replace("%botname%", bot.get_me().username or "Bot")
        text = text.replace("%hour%", datetime.now().strftime("%H:%M"))
        text = text.replace("%date%", datetime.now().strftime("%d.%m.%Y"))
        return text if text.strip() else "✨"
    return "✨"

# Anime ko'rsatish
def show_anime(chat_id: int, anime_id: int, user_id: int = None):
    """Animni ko'rsatish"""
    # Majburiy obunani tekshirish
    if user_id is not None:
        can_use, sub_message = joinchat(user_id, str(anime_id))
        if not can_use:
            bot.send_message(chat_id, sub_message["text"], 
                           reply_markup=sub_message["reply_markup"], parse_mode='HTML')
            return
    
    anime = get_anime(anime_id)
    if not anime:
        bot.send_message(chat_id, "❌ Ma'lumot topilmadi.")
        return
    
    # Qidiruv sonini oshirish
    anime["search_count"] = anime.get("search_count", 0) + 1
    update_anime(anime_id, anime)
    
    settings = get_settings()
    file_id = anime.get("rams", "")
    media_type = anime.get("media_type", "photo")
    
    # Eski ma'lumotlar uchun fallback
    is_video = False
    if "media_type" not in anime and file_id:
         # Agar explict type yo'q bo'lsa, try-catch bilan aniqlash qiyin, shuning uchun oddiy logika
         # Lekin noto'g'ri bo'lishi mumkin. Hozircha "B" bilan boshlansa video deb turamiz, 
         # lekin xatolik bo'lsa rasmga o'tamiz (try-except pastda)
         is_video = file_id.startswith("BAAC") or file_id.startswith("BAAH") or file_id.startswith("B")
    elif media_type == "video":
        is_video = True
    
    caption = f"""<b>🎬 Nomi: {anime.get('nom', 'Nomalum')}</b>

🎥 Qismi: {anime.get('qismi', '0')}
🌍 Davlati: {anime.get('davlat', 'Nomalum')}
🇺🇿 Tili: {anime.get('tili', 'Nomalum')}
📆 Yili: {anime.get('yili', 'Nomalum')}
🎞 Janri: {anime.get('janri', 'Nomalum')}

🔍 Qidirushlar soni: {anime.get('search_count', 0)}

🍿 {settings.get('anime_channel', '@username')}"""
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton("📥 Barchasini yuklash", callback_data=f"yuklanolish={anime_id}=all"))
    keyboard.row(types.InlineKeyboardButton("🌐 Saytdan ko'rish", url="https://anineouz.kesug.com/"))
    
    protect_content = settings.get("content_protect", "false").lower() == "true"
    
    protect_content = settings.get("content_protect", "false").lower() == "true"
    
    sent = False
    try:
        if is_video:
            bot.send_video(chat_id, file_id, caption=caption, parse_mode='HTML', 
                          reply_markup=keyboard, protect_content=protect_content)
        else:
            bot.send_photo(chat_id, file_id, caption=caption, parse_mode='HTML', 
                          reply_markup=keyboard, protect_content=protect_content)
        sent = True
    except Exception as e:
        # Xatolik bo'lsa (masalan Photo as Video degan xato), ikkinchi turni sinab ko'ramiz
        try:
            if is_video:
                 bot.send_photo(chat_id, file_id, caption=caption, parse_mode='HTML', 
                          reply_markup=keyboard, protect_content=protect_content)
            else:
                 bot.send_video(chat_id, file_id, caption=caption, parse_mode='HTML', 
                          reply_markup=keyboard, protect_content=protect_content)
        except Exception as e2:
            bot.send_message(chat_id, f"❌ Media yuklashda xatolik: {e2}")

@bot.message_handler(func=lambda m: m.text == get_key("key1"))
def handle_search(message: types.Message):
    """Anime qidirish"""
    user_id = message.from_user.id
    can_use, sub_message = joinchat(user_id)
    if not can_use:
        bot.reply_to(message, sub_message["text"], reply_markup=sub_message["reply_markup"], parse_mode='HTML')
        return
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(
        types.InlineKeyboardButton("🏷Anime nomi orqali", callback_data="searchByName"),
        types.InlineKeyboardButton("⏱ So'ngi yuklanganlar", callback_data="lastUploads")
    )
    keyboard.row(types.InlineKeyboardButton("💬Janr orqali qidirish", callback_data="searchByGenre"))
    keyboard.row(
        types.InlineKeyboardButton("📌Kod orqali", callback_data="searchByCode"),
        types.InlineKeyboardButton("👁️ Eng ko'p ko'rilgan", callback_data="topViewers")
    )
    keyboard.row(types.InlineKeyboardButton("📚Barcha animelar", callback_data="allAnimes"))
    
    settings = get_settings()
    web_url = settings.get("webapp_url", "")
    if web_url and settings.get("webapp_status", "off").lower() == "on":
        keyboard.row(types.InlineKeyboardButton("🌐 Web Animes", url=web_url))
    
    bot.reply_to(message, "<b>🔍Qidiruv tipini tanlang :</b>", reply_markup=keyboard, parse_mode='HTML')

@bot.message_handler(func=lambda m: m.text == get_key("key2") or m.text == "/start anipass")
def handle_vip(message: types.Message):
    """VIP bo'limi"""
    user_id = message.from_user.id
    can_use, sub_message = joinchat(user_id)
    if not can_use:
        bot.reply_to(message, sub_message["text"], reply_markup=sub_message["reply_markup"], parse_mode='HTML')
        return
    
    user = get_user(user_id)
    settings = get_settings()
    vip_price = settings.get("vip_price", 25000)
    valyuta = settings.get("valyuta", "so'm")
    
    if user.get("status") == "Oddiy":
        text = f"""<b>{get_key('key2')}'ga ulanish

{get_key('key2')}da qanday imkoniyatlar bor?
• VIP kanal uchun 1martalik havola beriladi
• Hech qanday reklamalarsiz botdan foydalanasiz
• Majburiy obunalik so'ralmaydi</b>

{get_key('key2')} haqida batafsil Qo'llanma bo'limidan olishiz mumkin!"""
        
        keyboard = types.InlineKeyboardMarkup()
        keyboard.row(types.InlineKeyboardButton(f"30 kun - {vip_price} {valyuta}", callback_data=f"shop=30"))
        keyboard.row(types.InlineKeyboardButton(f"60 kun - {vip_price*2} {valyuta}", callback_data=f"shop=60"))
        keyboard.row(types.InlineKeyboardButton(f"90 kun - {vip_price*3} {valyuta}", callback_data=f"shop=90"))
        bot.reply_to(message, text, reply_markup=keyboard, parse_mode='HTML')
    else:
        vip_end = user.get("vip_end", "")
        if vip_end:
            try:
                end_date = datetime.strptime(vip_end, "%d.%m.%Y %H:%M")
                if datetime.now() > end_date:
                    # VIP muddati tugagan
                    update_user(user_id, {"status": "Oddiy", "vip_days": 0, "vip_end": ""})
                    handle_vip(message)
                    return
                text = f"<b>Siz {get_key('key2')} sotib olgansiz!</b>\n\n⏳ Amal qilish muddati {vip_end} gacha"
            except:
                vip_days = user.get("vip_days", 0)
                if vip_days > 0:
                    expire_date = (datetime.now() + timedelta(days=vip_days)).strftime("%d.%m.%Y")
                    text = f"<b>Siz {get_key('key2')} sotib olgansiz!</b>\n\n⏳ Amal qilish muddati {expire_date} gacha"
                else:
                    update_user(user_id, {"status": "Oddiy", "vip_days": 0})
                    handle_vip(message)
                    return
        else:
            vip_days = user.get("vip_days", 0)
            if vip_days > 0:
                expire_date = (datetime.now() + timedelta(days=vip_days)).strftime("%d.%m.%Y")
                text = f"<b>Siz {get_key('key2')} sotib olgansiz!</b>\n\n⏳ Amal qilish muddati {expire_date} gacha"
            else:
                update_user(user_id, {"status": "Oddiy", "vip_days": 0})
                handle_vip(message)
                return
        
        keyboard = types.InlineKeyboardMarkup()
        keyboard.row(types.InlineKeyboardButton("🗓️ Uzaytirish", callback_data="uzaytirish"))
        bot.reply_to(message, text, reply_markup=keyboard, parse_mode='HTML')

@bot.message_handler(func=lambda m: m.text == get_key("key3"))
def handle_balance(message: types.Message):
    """Hisob"""
    user_id = message.from_user.id
    can_use, sub_message = joinchat(user_id)
    if not can_use:
        bot.reply_to(message, sub_message["text"], reply_markup=sub_message["reply_markup"], parse_mode='HTML')
        return
    
    user = get_user(user_id)
    settings = get_settings()
    valyuta = settings.get("valyuta", "so'm")
    
    bot.reply_to(message, f"#ID: <code>{user_id}</code>\nBalans: {user.get('balance', 0)} {valyuta}", 
                parse_mode='HTML')

@bot.message_handler(func=lambda m: m.text == get_key("key4"))
def handle_deposit(message: types.Message):
    """Pul kiritish"""
    user_id = message.from_user.id
    can_use, sub_message = joinchat(user_id)
    if not can_use:
        bot.reply_to(message, sub_message["text"], reply_markup=sub_message["reply_markup"], parse_mode='HTML')
        return
    
    text = "<b>💳 To'lov vositasini tanlang:</b>\n\n"
    
    # Hamyonlarni o'qish
    wallets_text = ""
    if os.path.exists("tizim/turi.txt"):
        with open("tizim/turi.txt", 'r', encoding='utf-8') as f:
            payment_types = [line.strip() for line in f.readlines() if line.strip()]
            for ptype in payment_types:
                if os.path.exists(f"tizim/{ptype}/wallet.txt"):
                    wallet_num = open(f"tizim/{ptype}/wallet.txt", 'r', encoding='utf-8').read().strip()
                    wallets_text += f"<b>{ptype}:</b> <code>{wallet_num}</code>\n"
    
    if wallets_text:
        text += wallets_text
        text += "\n<i>To'lov qilgandan so'ng chekni adminstratorga yuboring!</i>"
        
        keyboard = types.InlineKeyboardMarkup()
        if os.path.exists("admin/admins.txt"): # Asosiy adminni topish qiyinroq bo'lsa, shunchaki tugma qo'yamiz
             keyboard.row(types.InlineKeyboardButton("👨‍💻 Adminstrator", url=f"https://t.me/{ADMIN_ID}")) # Yoki user link
             # Aniqroq admin userini olish uchun
             admin_user = bot.get_chat(int(ADMIN_ID))
             if admin_user.username:
                 keyboard = types.InlineKeyboardMarkup()
                 keyboard.row(types.InlineKeyboardButton("👨‍💻 Adminstrator", url=f"https://t.me/{admin_user.username}"))
        
        bot.reply_to(message, text, reply_markup=keyboard, parse_mode='HTML')
    else:
        bot.reply_to(message, "<b>💳 Hozircha hamyonlar qo'shilmagan!</b>", parse_mode='HTML')

@bot.message_handler(func=lambda m: m.text == get_key("key6"))
def handle_sponsorship(message: types.Message):
    """Reklama va Homiylik"""
    user_id = message.from_user.id
    can_use, sub_message = joinchat(user_id)
    if not can_use:
        bot.reply_to(message, sub_message["text"], reply_markup=sub_message["reply_markup"], parse_mode='HTML')
        return
    
    if os.path.exists("matn/homiy.txt"):
        text = open("matn/homiy.txt", 'r', encoding='utf-8').read()
        bot.reply_to(message, text, parse_mode='HTML')
    else:
        bot.reply_to(message, "<b>Ma'lumot topilmadi!</b>", parse_mode='HTML')

@bot.message_handler(func=lambda m: m.text == get_key("key5"))
def handle_help(message: types.Message):
    """Qo'llanma"""
    user_id = message.from_user.id
    can_use, sub_message = joinchat(user_id)
    if not can_use:
        bot.reply_to(message, sub_message["text"], reply_markup=sub_message["reply_markup"], parse_mode='HTML')
        return
    
    if os.path.exists("matn/qollanma.txt"):
        text = open("matn/qollanma.txt", 'r', encoding='utf-8').read()
        name = message.from_user.first_name
        user_id = message.from_user.id
        text = text.replace("%first%", name)
        text = text.replace("%id%", str(user_id))
        text = text.replace("%hour%", datetime.now().strftime("%H:%M"))
        text = text.replace("%date%", datetime.now().strftime("%d.%m.%Y"))
        text = text.replace("%botname%", bot.get_me().username or "Bot")
        bot.reply_to(message, text, parse_mode='HTML')
    else:
        bot.reply_to(message, "<b>🙁 Qo'llanma qo'shilmagan!</b>", parse_mode='HTML')

@bot.message_handler(func=lambda m: m.text == "🗄 Boshqarish" or m.text == "/panel")
def handle_admin_panel(message: types.Message):
    """Admin panel"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    bot.reply_to(message, "<b>Admin paneliga xush kelibsiz!</b>", 
                reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
    clear_step(user_id)

@bot.message_handler(func=lambda m: m.text == "◀️ Orqaga")
def handle_back(message: types.Message):
    """Orqaga"""
    user_id = message.from_user.id
    is_admin_user = is_admin(user_id)
    bot.reply_to(message, "Bosh menyuga qaytdingiz", reply_markup=get_menu_keyboard(is_admin_user))
    clear_step(user_id)

# ============== CALLBACK HANDLERS ==============

@bot.callback_query_handler(func=lambda c: c.data.startswith("loadAnime="))
def handle_load_anime(callback: types.CallbackQuery):
    """Animni yuklash"""
    user_id = callback.from_user.id
    anime_id = int(callback.data.split("=")[1])
    show_anime(callback.message.chat.id, anime_id, user_id)
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("yuklanolish="))
def handle_download_episode(callback: types.CallbackQuery):
    """Epizod yuklab olish"""
    parts = callback.data.split("=")
    anime_id = int(parts[1])
    episode_arg = parts[2] if len(parts) > 2 else "1"
    
    episodes = get_anime_episodes(anime_id)
    if not episodes:
        bot.answer_callback_query(callback.id, "Epizod topilmadi!", show_alert=True)
        return

    # Barchasini yuklash moduli
    if episode_arg == "all":
        bot.answer_callback_query(callback.id, "🚀 Barcha qismlar yuborilmoqda...")
        # Sortlash: epizod raqami bo'yicha
        episodes.sort(key=lambda x: int(x.get("episode", 0)))
        
        sent_count = 0
        for episode in episodes:
            try:
                bot.send_video(callback.message.chat.id, episode["file_id"], 
                              caption=f"📺 {episode['episode']}-qism", 
                              protect_content=get_settings().get("content_protect", "false").lower() == "true")
                sent_count += 1
                time.sleep(0.5) # Anti-flood
            except Exception as e:
                print(f"Video yuborishda xatolik: {e}")
        
        bot.send_message(callback.message.chat.id, f"✅ <b>Jami {sent_count} ta qism yuborildi!</b>", parse_mode='HTML')
        return

    episode_num = int(episode_arg)
    
    # Epizodni topish
    episode = next((e for e in episodes if e.get("episode") == episode_num), None)
    if not episode:
        bot.answer_callback_query(callback.id, "Bu epizod mavjud emas!", show_alert=True)
        return
    
    # Videoni yuborish
    try:
        bot.send_video(callback.message.chat.id, episode["file_id"], 
                      caption=f"📺 {episode_num}-qism", 
                      protect_content=get_settings().get("content_protect", "false").lower() == "true")
        
        # Klaviatura yaratish (orqaga/oldinga)
        keyboard = types.InlineKeyboardMarkup()
        if episode_num > 1:
            keyboard.row(types.InlineKeyboardButton("⬅️ Oldingi", callback_data=f"yuklanolish={anime_id}={episode_num-1}"))
        if episode_num < len(episodes):
            keyboard.row(types.InlineKeyboardButton("Keyingi ➡️", callback_data=f"yuklanolish={anime_id}={episode_num+1}"))
        
        bot.answer_callback_query(callback.id, f"{episode_num}-qism yuborildi!")
    except Exception as e:
        bot.answer_callback_query(callback.id, f"Xatolik: {str(e)}", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data == "searchByName")
def handle_search_by_name(callback: types.CallbackQuery):
    """Nom bo'yicha qidirish"""
    bot.edit_message_text("Anime nomini yuboring:", callback.message.chat.id, 
                         callback.message.message_id, reply_markup=None)
    set_step(callback.from_user.id, "search_name")
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "searchByCode")
def handle_search_by_code(callback: types.CallbackQuery):
    """Kod bo'yicha qidirish"""
    bot.edit_message_text("Anime kodini yuboring:", callback.message.chat.id, 
                         callback.message.message_id, reply_markup=None)
    set_step(callback.from_user.id, "search_code")
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "searchByGenre")
def handle_search_by_genre(callback: types.CallbackQuery):
    """Janr bo'yicha qidirish"""
    bot.edit_message_text("Janr nomini yuboring:", callback.message.chat.id, 
                         callback.message.message_id, reply_markup=None)
    set_step(callback.from_user.id, "search_genre")
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "allAnimes")
def handle_all_animes(callback: types.CallbackQuery):
    """Barcha animelar"""
    animes = get_animes()
    if not animes:
        bot.answer_callback_query(callback.id, "Hozircha anime mavjud emas!", show_alert=True)
        return
    
    keyboard = types.InlineKeyboardMarkup()
    for i, (anime_id, anime) in enumerate(list(animes.items())[:10], 1):
        keyboard.row(types.InlineKeyboardButton(f"{i}. {anime.get('nom', 'Nomalum')}", 
                                               callback_data=f"loadAnime={anime_id}"))
    
    bot.edit_message_text("<b>⬇️ Qidiruv natijalari:</b>", callback.message.chat.id, 
                         callback.message.message_id, reply_markup=keyboard, parse_mode='HTML')
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "lastUploads" or c.data == "topViewers")
def handle_vip_search(callback: types.CallbackQuery):
    """VIP qidiruvlar"""
    user = get_user(callback.from_user.id)
    if user.get("status") != "VIP":
        settings = get_settings()
        bot.answer_callback_query(callback.id, 
                                 f"Ushbu funksiyadan foydalanish uchun {get_key('key2')} sotib olishingiz zarur!", 
                                 show_alert=True)
        return
    
    animes = get_animes()
    if not animes:
        bot.answer_callback_query(callback.id, "Hozircha anime mavjud emas!", show_alert=True)
        return
    
    # Sort qilish
    anime_list = list(animes.items())
    if callback.data == "lastUploads":
        anime_list.sort(key=lambda x: x[1].get("date", ""), reverse=True)
    elif callback.data == "topViewers":
        anime_list.sort(key=lambda x: x[1].get("search_count", 0))
    
    keyboard = types.InlineKeyboardMarkup()
    for i, (anime_id, anime) in enumerate(anime_list[:10], 1):
        keyboard.row(types.InlineKeyboardButton(f"{i}. {anime.get('nom', 'Nomalum')}", 
                                               callback_data=f"loadAnime={anime_id}"))
    
    bot.edit_message_text("<b>⬇️ Qidiruv natijalari:</b>", callback.message.chat.id, 
                         callback.message.message_id, reply_markup=keyboard, parse_mode='HTML')
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("shop="))
def handle_shop(callback: types.CallbackQuery):
    """VIP sotib olish"""
    user_id = callback.from_user.id
    days = int(callback.data.split("=")[1])
    
    user = get_user(user_id)
    settings = get_settings()
    vip_price = settings.get("vip_price", 25000)
    valyuta = settings.get("valyuta", "so'm")
    
    total_price = (vip_price // 30) * days
    balance = user.get("balance", 0)
    
    if balance >= total_price:
        # VIP qo'shish
        current_end = user.get("vip_end", "")
        if current_end:
            try:
                end_date = datetime.strptime(current_end, "%d.%m.%Y %H:%M")
                new_end = end_date + timedelta(days=days)
            except:
                new_end = datetime.now() + timedelta(days=days)
        else:
            new_end = datetime.now() + timedelta(days=days)
        
        vip_end_str = new_end.strftime("%d.%m.%Y %H:%M")
        
        if user.get("status") == "Oddiy":
            update_user(user_id, {
                "status": "VIP", 
                "vip_days": days, 
                "balance": balance - total_price,
                "vip_end": vip_end_str
            })
            bot.edit_message_text(f"<b>💎 VIP - statusga muvaffaqiyatli o'tdingiz.</b>", 
                                callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
        else:
            current_days = user.get("vip_days", 0)
            new_days = current_days + days
            update_user(user_id, {
                "vip_days": new_days, 
                "balance": balance - total_price,
                "vip_end": vip_end_str
            })
            bot.edit_message_text(f"<b>💎 VIP - statusni muvaffaqiyatli uzaytirdingiz.</b>", 
                                callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    else:
        bot.answer_callback_query(callback.id, "Hisobingizda yetarli mablag' mavjud emas!", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data == "uzaytirish")
def handle_extend_vip(callback: types.CallbackQuery):
    """VIP uzaytirish"""
    settings = get_settings()
    vip_price = settings.get("vip_price", 25000)
    valyuta = settings.get("valyuta", "so'm")
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton(f"30 kun - {vip_price} {valyuta}", callback_data=f"shop=30"))
    keyboard.row(types.InlineKeyboardButton(f"60 kun - {vip_price*2} {valyuta}", callback_data=f"shop=60"))
    keyboard.row(types.InlineKeyboardButton(f"90 kun - {vip_price*3} {valyuta}", callback_data=f"shop=90"))
    
    bot.edit_message_text("❗ Obunani necha kunga uzaytirmoqchisiz?", callback.message.chat.id, 
                         callback.message.message_id, reply_markup=keyboard)
    bot.answer_callback_query(callback.id)

# ============== ADMIN FUNCTIONS ==============

@bot.message_handler(func=lambda m: m.text == "📬 Post tayyorlash")
def handle_post_prepare(message: types.Message):
    """Post tayyorlash"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    bot.reply_to(message, "<b>🆔 Anime kodini kiriting:</b>", 
                reply_markup=get_back_keyboard(), parse_mode='HTML')
    set_step(user_id, "createPost")

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "createPost")
def handle_post_code(message: types.Message):
    """Post uchun anime kodi"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    if not message.text.isdigit():
        bot.reply_to(message, "❗ Faqat raqam kiriting!")
        return
    
    anime_id = int(message.text)
    anime = get_anime(anime_id)
    if not anime:
        bot.reply_to(message, "❌ Anime topilmadi!")
        return
    
    # Kanallar ro'yxatini olish (post yuborish uchun - faqat anime_kanal.txt dan)
    channels = []
    if os.path.exists("admin/anime_kanal.txt"):
        with open("admin/anime_kanal.txt", 'r', encoding='utf-8') as f:
            channels = [line.strip() for line in f.readlines() if line.strip()]
    
    if not channels:
        bot.reply_to(message, "❌ Kanal qo'shilmagan! Avval kanal qo'shing.", 
                    reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    keyboard = types.InlineKeyboardMarkup()
    for channel in channels:
        channel_name = channel.replace("@", "")
        keyboard.row(types.InlineKeyboardButton(f"📤 {channel} ga yuborish", 
                                               callback_data=f"sendto={channel}|{anime_id}"))
    
    keyboard.row(types.InlineKeyboardButton("📡 BARCHA kanallarga yuborish", 
                                           callback_data=f"sendto=ALL|{anime_id}"))
    
    bot.reply_to(message, f"📬 Qaysi kanalga yuborilsin?\n\nAnime: <b>{anime.get('nom', 'Nomalum')}</b>", 
                reply_markup=keyboard, parse_mode='HTML')
    clear_step(user_id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("sendto="))
def handle_send_post(callback: types.CallbackQuery):
    """Postni kanalga yuborish"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    try:
        parts = callback.data.split("=")[1]
        channel, anime_id = parts.split("|")
        anime_id = int(anime_id)
        
        anime = get_anime(anime_id)
        if not anime:
            bot.answer_callback_query(callback.id, "❌ Anime topilmadi!", show_alert=True)
            return
        
        settings = get_settings()
        web_url = settings.get("webapp_url", "")
        
        # Post matnini yaratish
        post_text = create_post_text(anime)
        
        # Inline tugmalarni yaratish
        keyboard = create_post_buttons(anime_id, web_url)
        
        file_id = anime.get("rams", "")
        # Video yoki rasm ekanligini aniqlash
        media_type = anime.get("media_type", "photo")
        is_video = False
        
        if "media_type" in anime:
            is_video = (media_type == "video")
        elif file_id:
             # Fallback
             is_video = file_id.startswith("BAAC") or file_id.startswith("BAAH") or file_id.startswith("B")
        
        protect_content = settings.get("content_protect", "false").lower() == "true"
        
        if channel == "ALL":
            # Barcha kanallarga yuborish
            channels = []
            if os.path.exists("admin/anime_kanal.txt"):
                with open("admin/anime_kanal.txt", 'r', encoding='utf-8') as f:
                    channels = [line.strip() for line in f.readlines() if line.strip()]
            
            sent_count = 0
            failed_count = 0
            failed_channels = []
            
            for ch in channels:
                try:
                    if is_video:
                        bot.send_video(ch, file_id, caption=post_text, parse_mode='HTML', 
                                     reply_markup=keyboard, protect_content=protect_content)
                    else:
                        bot.send_photo(ch, file_id, caption=post_text, parse_mode='HTML', 
                                     reply_markup=keyboard, protect_content=protect_content)
                    sent_count += 1
                    time.sleep(0.1)  # Rate limiting
                except Exception as e:
                    failed_count += 1
                    failed_channels.append(ch)
                    print(f"Kanalga yuborishda xatolik {ch}: {e}")
                    # Admin ga xatolik haqida xabar (agar kerak bo'lsa konsolga chiqarish yetarli)
            
            result_text = f"✅ Post yuborildi!\n\n✅ Muvaffaqiyatli: {sent_count}"
            if failed_count > 0:
                result_text += f"\n❌ Xatolik: {failed_count}"
                if len(failed_channels) <= 3:
                    result_text += f"\nKanal: {', '.join(failed_channels)}"
            
            bot.edit_message_text(result_text, 
                                 callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
        else:
            # Bitta kanalga yuborish
            try:
                # Avval video sifatida sinab ko'ramiz, agar xatolik bo'lsa rasm sifatida yuboramiz
                sent = False
                try:
                    if is_video:
                        bot.send_video(channel, file_id, caption=post_text, parse_mode='HTML', 
                                     reply_markup=keyboard, protect_content=protect_content)
                    else:
                        bot.send_photo(channel, file_id, caption=post_text, parse_mode='HTML', 
                                     reply_markup=keyboard, protect_content=protect_content)
                    sent = True
                except:
                    # Agar video bo'lmasa, rasm sifatida sinab ko'ramiz
                    try:
                        bot.send_photo(channel, file_id, caption=post_text, parse_mode='HTML', 
                                     reply_markup=keyboard, protect_content=protect_content)
                        sent = True
                    except:
                        # Agar rasm ham bo'lmasa, video sifatida sinab ko'ramiz
                        bot.send_video(channel, file_id, caption=post_text, parse_mode='HTML', 
                                     reply_markup=keyboard, protect_content=protect_content)
                        sent = True
                
                if sent:
                    bot.edit_message_text(f"✅ Post {channel} ga yuborildi!", 
                                         callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
            except Exception as e:
                error_msg = str(e)
                if "chat not found" in error_msg.lower() or "chat_id" in error_msg.lower():
                    error_msg = "Kanal topilmadi yoki bot admin emas!"
                elif "forbidden" in error_msg.lower():
                    error_msg = "Bot bu kanalga yozish huquqiga ega emas!"
                bot.edit_message_text(f"❌ Xatolik: {error_msg}", 
                                     callback.message.chat.id, callback.message.message_id)
        
        bot.answer_callback_query(callback.id)
    except Exception as e:
        bot.answer_callback_query(callback.id, f"Xatolik: {str(e)}", show_alert=True)
        print(f"Post yuborishda xatolik: {e}")

def create_post_text(anime: dict) -> str:
    """Post matnini yaratish"""
    return f"""
<b>🏷️ Anime nomi: </b>{anime.get('nom', 'Nomalum')}
<b>🖋️ Janri:</b> {anime.get('janri', 'Nomalum')}
<b>🎞️ Qismlar soni:</b> {anime.get('qismi', '0')}
<b>🎙️ Ovoz berdi:</b> {anime.get('aniType', 'Nomalum')}
<b>💭 Tili:</b> {anime.get('tili', 'Nomalum')}"""

def create_post_buttons(anime_id: int, web_url: str = "") -> types.InlineKeyboardMarkup:
    """Post uchun inline tugmalar"""
    keyboard = types.InlineKeyboardMarkup()
    bot_username = bot.get_me().username
    
    # User talabi: faqat 2ta tugma: Barchasini yuklash va Sayt
    
    # Barchasini yuklash (botga start=anime_id beradi, bot esa barchasini yuboradi)
    # Eslatma: start=anime_id qilinganda userga shu anime haqida info chiqadi va "Barchasini yuklash" tugmasi bo'ladi.
    # Agar to'g'ridan to'g'ri yuklash kerak bo'lsa, start=dl_all_{anime_id} kabi parametr kerak.
    # Lekin user shunchaki "Barchasini yuklash" tugmasini xohlagan.
    keyboard.row(types.InlineKeyboardButton("📥 Barchasini yuklash", 
                                           url=f"https://t.me/{bot_username}?start={anime_id}")) # Hozircha oddiy start
    
    if web_url and get_settings().get("webapp_status", "off").lower() == "on":
        keyboard.row(types.InlineKeyboardButton("🌐 Saytdan ko'rish", url=web_url))
    else:
        keyboard.row(types.InlineKeyboardButton("🌐 Saytdan ko'rish", url="https://anineouz.kesug.com/"))
    
    return keyboard

def get_channels() -> list:
    """Kanallar ro'yxatini olish"""
    if os.path.exists("admin/anime_kanal.txt"):
        with open("admin/anime_kanal.txt", 'r', encoding='utf-8') as f:
            channels = [line.strip() for line in f.readlines() if line.strip()]
        return channels
    return []

@bot.message_handler(func=lambda m: m.text == "🎥 Animelar sozlash")
def handle_anime_settings(message: types.Message):
    """Anime sozlash"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton("➕ Anime qo'shish", callback_data="add-anime"))
    keyboard.row(types.InlineKeyboardButton("✏️ Anime tahrirlash", callback_data="edit-anime"))
    keyboard.row(types.InlineKeyboardButton("📥 Qism qo'shish", callback_data="add-episode"))
    
    bot.reply_to(message, "<b>Anime boshqaruvi:</b>", reply_markup=keyboard, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data == "add-anime")
def handle_add_anime_start(callback: types.CallbackQuery):
    """Anime qo'shishni boshlash"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    bot.edit_message_text("Anime nomini kiriting:", callback.message.chat.id, 
                         callback.message.message_id, reply_markup=None)
    set_step(user_id, "anime-name")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "anime-name")
def handle_anime_name(message: types.Message):
    """Anime nomi"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    # Step ma'lumotlarini saqlash
    step_data_file = f"step/{user_id}_anime.json"
    with open(step_data_file, 'w', encoding='utf-8') as f:
        json.dump({"nom": message.text}, f, ensure_ascii=False)
    
    bot.reply_to(message, "🎥 Qismlar sonini kiriting:", reply_markup=get_back_keyboard())
    set_step(user_id, "anime-episodes")

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "anime-episodes")
def handle_anime_episodes(message: types.Message):
    """Anime qismlari soni"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if not message.text.isdigit():
        bot.reply_to(message, "❗ Faqat raqam kiriting!")
        return
    
    step_data_file = f"step/{user_id}_anime.json"
    step_data = load_json(step_data_file, {})
    step_data["qismi"] = message.text
    save_json(step_data_file, step_data)
    
    bot.reply_to(message, "🌍 Davlatini kiriting:", reply_markup=get_back_keyboard())
    set_step(user_id, "anime-country")

@bot.message_handler(func=lambda m: get_step(m.from_user.id).startswith("anime-"))
def handle_anime_steps(message: types.Message):
    """Anime qo'shishning qolgan qadamlari"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    step = get_step(user_id)
    step_data_file = f"step/{user_id}_anime.json"
    step_data = load_json(step_data_file, {})
    
    if step == "anime-country":
        step_data["davlat"] = message.text
        save_json(step_data_file, step_data)
        bot.reply_to(message, "🗣 Tilini kiriting:", reply_markup=get_back_keyboard())
        set_step(user_id, "anime-language")
    
    elif step == "anime-language":
        step_data["tili"] = message.text
        save_json(step_data_file, step_data)
        bot.reply_to(message, "📆 Qaysi yilda ishlab chiqarilganini kiriting:", reply_markup=get_back_keyboard())
        set_step(user_id, "anime-year")
    
    elif step == "anime-year":
        step_data["yili"] = message.text
        save_json(step_data_file, step_data)
        bot.reply_to(message, "🎞 Janrlarini kiriting:\n\n<i>Na'muna: Drama, Fantastika, Sarguzash</i>", 
                    reply_markup=get_back_keyboard(), parse_mode='HTML')
        set_step(user_id, "anime-genre")
    
    elif step == "anime-genre":
        step_data["janri"] = message.text
        save_json(step_data_file, step_data)
        bot.reply_to(message, "🎙️ Fandub nomini kiriting:\n\n<i>Na'muna: @anineo_uz</i>", 
                    reply_markup=get_back_keyboard(), parse_mode='HTML')
        set_step(user_id, "anime-fandub")
    
    elif step == "anime-fandub":
        step_data["aniType"] = message.text
        save_json(step_data_file, step_data)
        bot.reply_to(message, "🏞 Rasmini yoki 60 soniyadan oshmagan video yuboring:", 
                    reply_markup=get_back_keyboard())
        set_step(user_id, "anime-picture")

@bot.message_handler(content_types=['photo', 'video'], func=lambda m: get_step(m.from_user.id) == "anime-picture")
def handle_anime_picture(message: types.Message):
    """Anime rasmi/videosi"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    step_data_file = f"step/{user_id}_anime.json"
    step_data = load_json(step_data_file, {})
    
    file_id = None
    if message.photo:
        file_id = message.photo[-1].file_id
    elif message.video:
        if message.video.duration and message.video.duration > 60:
            bot.reply_to(message, "⚠️ Video 60 soniyadan oshmasligi kerak!")
            return
        file_id = message.video.file_id
    
    if not file_id:
        bot.reply_to(message, "⚠️ Iltimos, rasm yoki 60 soniyadan oshmagan video yuboring!")
        return
    
    media_type = "video" if message.video else "photo"
    step_data["rams"] = file_id
    step_data["media_type"] = media_type
    anime_id = add_anime(step_data)
    
    # Step fayllarni o'chirish
    if os.path.exists(step_data_file):
        os.remove(step_data_file)
    clear_step(user_id)
    
    bot.reply_to(message, f"<b>✅ Anime qo'shildi!</b>\n\n<b>Anime kodi:</b> <code>{anime_id}</code>", 
                reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data == "edit-anime")
def handle_edit_anime_start(callback: types.CallbackQuery):
    """Anime tahrirlashni boshlash"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    bot.edit_message_text("Anime kodini kiriting:", callback.message.chat.id, 
                         callback.message.message_id, reply_markup=None)
    set_step(user_id, "edit-anime-code")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "edit-anime-code")
def handle_edit_anime_code(message: types.Message):
    """Tahrirlash uchun anime kodini olish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if not message.text.isdigit():
        bot.reply_to(message, "❗ Faqat raqam kiriting!")
        return
    
    anime_id = int(message.text)
    anime = get_anime(anime_id)
    if not anime:
        bot.reply_to(message, "❗ Anime topilmadi!")
        clear_step(user_id)
        return
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton("✏️ Nomini", callback_data=f"editAnime-nom-{anime_id}"))
    keyboard.row(types.InlineKeyboardButton("✏️ Qismini", callback_data=f"editAnime-qismi-{anime_id}"))
    keyboard.row(types.InlineKeyboardButton("✏️ Davlatini", callback_data=f"editAnime-davlat-{anime_id}"))
    keyboard.row(types.InlineKeyboardButton("✏️ Tilini", callback_data=f"editAnime-tili-{anime_id}"))
    keyboard.row(types.InlineKeyboardButton("✏️ Yilini", callback_data=f"editAnime-yili-{anime_id}"))
    keyboard.row(types.InlineKeyboardButton("✏️ Janrini", callback_data=f"editAnime-janri-{anime_id}"))
    keyboard.row(types.InlineKeyboardButton("🖼️ Rasmini", callback_data=f"editAnime-image-{anime_id}"))
    keyboard.row(types.InlineKeyboardButton("🗑️ O'chirish", callback_data=f"editAnime-delete-{anime_id}"))
    
    bot.reply_to(message, f"<b>❓ Nimani tahrirlamoqchisiz?</b>\n\nAnime: <b>{anime.get('nom', 'Nomalum')}</b>", 
                reply_markup=keyboard, parse_mode='HTML')
    clear_step(user_id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("editAnime-"))
def handle_edit_anime_field(callback: types.CallbackQuery):
    """Anime maydonini tahrirlash"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    parts = callback.data.split("-")
    field = parts[1]
    anime_id = int(parts[2])
    
    if field == "delete":
        keyboard = types.InlineKeyboardMarkup()
        keyboard.row(
            types.InlineKeyboardButton("✅ Ha", callback_data=f"confirm-delete-{anime_id}"),
            types.InlineKeyboardButton("❌ Yo'q", callback_data="cancel-delete")
        )
        bot.edit_message_text(f"❗ Ushbu animeni va uning barcha qismlarini o'chirishni istaysizmi?\nID: <b>{anime_id}</b>", 
                             callback.message.chat.id, callback.message.message_id, 
                             reply_markup=keyboard, parse_mode='HTML')
        bot.answer_callback_query(callback.id)
        return
    
    if field == "image":
        bot.edit_message_text("🏞 Rasmini yoki 60 soniyadan oshmagan video yuboring:", 
                             callback.message.chat.id, callback.message.message_id, reply_markup=None)
        set_step(user_id, f"editAnime-image-{anime_id}")
    else:
        field_names = {
            "nom": "nomi",
            "qismi": "qismi",
            "davlat": "davlatini",
            "tili": "tilini",
            "yili": "yilini",
            "janri": "janrini"
        }
        field_name = field_names.get(field, field)
        bot.edit_message_text(f"Yangi {field_name}ni kiriting:", 
                             callback.message.chat.id, callback.message.message_id, reply_markup=None)
        set_step(user_id, f"editAnime-{field}-{anime_id}")
    
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id).startswith("editAnime-"))
def handle_edit_anime_input(message: types.Message):
    """Anime tahrirlash kiritilgan ma'lumot"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    step = get_step(user_id)
    parts = step.split("-")
    field = parts[1]
    anime_id = int(parts[2])
    
    anime = get_anime(anime_id)
    if not anime:
        bot.reply_to(message, "❗ Anime topilmadi!")
        clear_step(user_id)
        return
    
    if field == "image":
        file_id = None
        if message.photo:
            file_id = message.photo[-1].file_id
        elif message.video:
            if message.video.duration and message.video.duration > 60:
                bot.reply_to(message, "⚠️ Video 60 soniyadan oshmasligi kerak!")
                return
            file_id = message.video.file_id
        
        if not file_id:
            bot.reply_to(message, "⚠️ Iltimos, rasm yoki 60 soniyadan oshmagan video yuboring!")
            return
        
        media_type = "video" if message.video else "photo"
        update_anime(anime_id, {"rams": file_id, "media_type": media_type})
        bot.reply_to(message, "✅ Rasm muvaffaqiyatli yangilandi!", reply_markup=get_admin_panel_keyboard())
    elif field in ["qismi", "yili"]:
        if message.text.isdigit():
            update_anime(anime_id, {field: int(message.text) if field == "qismi" else message.text})
            bot.reply_to(message, "✅ Saqlandi.", reply_markup=get_admin_panel_keyboard())
        else:
            bot.reply_to(message, "❗ Faqat raqamlardan foydalaning.")
            return
    else:
        update_anime(anime_id, {field: message.text})
        bot.reply_to(message, "✅ Saqlandi.", reply_markup=get_admin_panel_keyboard())
    
    clear_step(user_id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("confirm-delete-"))
def handle_confirm_delete(callback: types.CallbackQuery):
    """Animeni o'chirishni tasdiqlash"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    anime_id = int(callback.data.replace("confirm-delete-", ""))
    
    delete_anime(anime_id)
    bot.edit_message_text(f"✅ <b>Anime o'chirildi!</b>\n\nID: <code>{anime_id}</code>", 
                         callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "cancel-delete")
def handle_cancel_delete(callback: types.CallbackQuery):
    """O'chirishni bekor qilish"""
    bot.edit_message_text("❌ Bekor qilindi", callback.message.chat.id, callback.message.message_id)
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "add-episode")
def handle_add_episode_start(callback: types.CallbackQuery):
    """Qism qo'shishni boshlash"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    bot.edit_message_text("🔢 Anime kodini kiriting:", callback.message.chat.id, 
                         callback.message.message_id, reply_markup=None)
    set_step(user_id, "episode-code")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "episode-code")
def handle_episode_code(message: types.Message):
    """Epizod kodini olish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if not message.text.isdigit():
        bot.reply_to(message, "❗ Faqat raqam kiriting!")
        return
    
    anime_id = int(message.text)
    anime = get_anime(anime_id)
    if not anime:
        bot.reply_to(message, "❗ Anime topilmadi!")
        return
    
    step_data_file = f"step/{user_id}_episode.json"
    save_json(step_data_file, {"anime_id": anime_id})
    
    bot.reply_to(message, "🎥 Ushbu kodga tegishlik anime qismini yuboring:", reply_markup=get_back_keyboard())
    set_step(user_id, "episode-video")

@bot.message_handler(content_types=['video'], func=lambda m: get_step(m.from_user.id) == "episode-video")
def handle_episode_video(message: types.Message):
    """Epizod videosini olish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    step_data_file = f"step/{user_id}_episode.json"
    step_data = load_json(step_data_file, {})
    anime_id = step_data.get("anime_id")
    
    if not anime_id:
        bot.reply_to(message, "❗ Xatolik yuz berdi!")
        clear_step(user_id)
        return
    
    file_id = message.video.file_id
    caption = message.caption or ""
    
    # ===== FIX: Caption dan epizod raqamini aniqlash =====
    episode_num = 0
    
    # "1-qism", "2-qism" formatini qidirish
    match = re.search(r'(\d+)\s*[-]?\s*qism', caption, re.IGNORECASE | re.UNICODE)
    if match:
        episode_num = int(match.group(1))
    else:
        # "Naruto 1", "Episode 5" kabi formatlarni qidirish
        match = re.search(r'(\d+)', caption)
        if match:
            # Faqat bitta raqam bo'lsa yoki birinchi raqamni olish
            episode_num = int(match.group(1))
    
    # Qismlarni tartiblash va race condition tekshirish
    # Threading lock orqali sinxronlashtirish
    with episode_lock:
        episodes = get_anime_episodes(anime_id)
        
        # Agar caption dan raqam topilmasa, avtomatik raqamlash
        if episode_num == 0:
            # Mavjud qismlarning eng kattasini topish
            max_ep = 0
            if episodes:
                for ep in episodes:
                    try:
                        ep_num = int(ep.get("episode", 0))
                        if ep_num > max_ep:
                            max_ep = ep_num
                    except:
                        pass
            
            episode_num = max_ep + 1
        
        add_episode(anime_id, file_id, episode_num)
    
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.row(types.KeyboardButton("✅ Tugatish"))

    bot.reply_to(message, f"<b>✅ {anime_id} raqamli animega {episode_num}-qism yuklandi!</b>\n\n<i>Yana yuklash uchun keyingi qismni yuboring. Tugatish uchun '✅ Tugatish' ni bosing.</i>", 
                reply_markup=keyboard, parse_mode='HTML')


@bot.message_handler(func=lambda m: m.text == "✅ Tugatish" and get_step(m.from_user.id) == "episode-video")
def handle_episode_video_finish(message: types.Message):
    """Epizod yuklashni tugatish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    step_data_file = f"step/{user_id}_episode.json"
    if os.path.exists(step_data_file):
        os.remove(step_data_file)
    clear_step(user_id)
    
    bot.reply_to(message, "✅ <b>Barcha qismlar yuklandi!</b>", 
                reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')


# Python 3.6 da xato bermasligi uchun ":" dan keyingi turlarni olib tashladik
@bot.chat_join_request_handler()
def handle_join_request(request):
    """Kanalga qo'shilish so'rovi"""
    try:
        # Python 3.6 uchun xavfsiz o'zgaruvchilarni olish
        user_id = request.from_user.id
        channel_id = str(request.chat.id)
        
        # ID formatlarini to'g'rilash
        mark_request_sent(user_id, channel_id)
        if channel_id.startswith("-100"):
            mark_request_sent(user_id, channel_id.replace("-100", ""))
            
    except Exception as e:
        # Xatolikni logga chiqarish (ixtiyoriy)
        print("Join request xatosi:", e)
# Qidiruvni qayta ishlash
@bot.message_handler(func=lambda m: get_step(m.from_user.id) in ["search_name", "search_code", "search_genre"])
def handle_search_input(message: types.Message):
    """Qidiruv matnini qayta ishlash"""
    user_id = message.from_user.id
    step = get_step(user_id)
    
    animes = get_animes()
    results = []
    
    if step == "search_name":
        # Nom bo'yicha qidirish
        query = message.text.lower()
        for anime_id, anime in animes.items():
            if query in anime.get("nom", "").lower():
                results.append((anime_id, anime))
    
    elif step == "search_code":
        # Kod bo'yicha qidirish
        if message.text.isdigit() and message.text in animes:
            results.append((message.text, animes[message.text]))
    
    elif step == "search_genre":
        # Janr bo'yicha qidirish
        query = message.text.lower()
        for anime_id, anime in animes.items():
            if query in anime.get("janri", "").lower():
                results.append((anime_id, anime))
    
    clear_step(user_id)
    
    if not results:
        bot.reply_to(message, f"<b>[ {message.text} ] jariga tegishli anime topilmadi😔</b>\n\n• Boshqa qidiruvni yuboring", 
                    parse_mode='HTML', reply_markup=get_menu_keyboard(is_admin(user_id)))
        return
    
    keyboard = types.InlineKeyboardMarkup()
    for i, (anime_id, anime) in enumerate(results[:10], 1):
        keyboard.row(types.InlineKeyboardButton(f"{i}. {anime.get('nom', 'Nomalum')}", 
                                               callback_data=f"loadAnime={anime_id}"))
    
    bot.reply_to(message, "<b>⬇️ Qidiruv natijalari:</b>", reply_markup=keyboard, 
                parse_mode='HTML')

# ============== ADMIN STATISTICS ==============

@bot.message_handler(func=lambda m: m.text == "📊 Statistika")
def handle_statistics(message: types.Message):
    """Statistika"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    users = get_users()
    animes = get_animes()
    episodes = get_episodes()
    
    total_users = len(users)
    vip_users = len([u for u in users.values() if u.get("status") == "VIP"])
    total_animes = len(animes)
    total_episodes = len(episodes)
    
    text = f"""<b>📊 Bot statistikasi:</b>

👥 <b>Jami foydalanuvchilar:</b> {total_users}
💎 <b>VIP foydalanuvchilar:</b> {vip_users}
🎬 <b>Jami animelar:</b> {total_animes}
📺 <b>Jami epizodlar:</b> {total_episodes}"""
    
    bot.reply_to(message, text, parse_mode='HTML')

# ============== ADMIN MESSAGE SENDING ==============

@bot.message_handler(func=lambda m: m.text == "✉ Xabar Yuborish")
def handle_send_message(message: types.Message):
    """Xabar yuborish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    bot.reply_to(message, "<b>📨 Xabarni yuboring:</b>\n\nYuborilishi kerak bo'lgan xabarni yozing:", 
                reply_markup=get_back_keyboard(), parse_mode='HTML')
    set_step(user_id, "send_message")

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "send_message")
def handle_message_text(message: types.Message):
    """Xabar matnini qayta ishlash"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(
        types.InlineKeyboardButton("✅ Yuborish", callback_data=f"confirm_send"),
        types.InlineKeyboardButton("❌ Bekor", callback_data="cancel_send")
    )
    
    # Xabarni saqlash
    step_data_file = f"step/{user_id}_message.json"
    save_json(step_data_file, {"text": message.text or message.caption, "parse_mode": "HTML"})
    
    bot.reply_to(message, f"<b>Xabar ko'rinishi:</b>\n\n{message.text or message.caption}\n\n\nYuborishni tasdiqlaysizmi?", 
                reply_markup=keyboard, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data == "confirm_send")
def handle_confirm_send(callback: types.CallbackQuery):
    """Xabar yuborishni tasdiqlash"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    step_data_file = f"step/{user_id}_message.json"
    if not os.path.exists(step_data_file):
        bot.answer_callback_query(callback.id, "Xatolik!", show_alert=True)
        return
    
    msg_data = load_json(step_data_file)
    users = get_users()
    
    sent = 0
    failed = 0
    
    bot.edit_message_text("⏳ Xabarlar yuborilmoqda...", callback.message.chat.id, 
                         callback.message.message_id)
    
    for user_id_str in users.keys():
        try:
            bot.send_message(int(user_id_str), msg_data["text"], parse_mode=msg_data.get("parse_mode", "HTML"))
            sent += 1
            time.sleep(0.05)  # Rate limiting uchun
        except:
            failed += 1
    
    # Step faylni o'chirish
    if os.path.exists(step_data_file):
        os.remove(step_data_file)
    clear_step(user_id)
    
    bot.edit_message_text(f"<b>✅ Xabarlar yuborildi!</b>\n\n✅ Muvaffaqiyatli: {sent}\n❌ Xatolik: {failed}", 
                         callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "cancel_send")
def handle_cancel_send(callback: types.CallbackQuery):
    """Xabar yuborishni bekor qilish"""
    user_id = callback.from_user.id
    step_data_file = f"step/{user_id}_message.json"
    if os.path.exists(step_data_file):
        os.remove(step_data_file)
    clear_step(user_id)
    bot.edit_message_text("❌ Bekor qilindi", callback.message.chat.id, callback.message.message_id)
    bot.answer_callback_query(callback.id)

# ============== ADMIN SETTINGS ==============

@bot.message_handler(func=lambda m: m.text == "*️⃣ Birlamchi sozlamalar")
def handle_main_settings(message: types.Message):
    """Birlamchi sozlamalar"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton("💰 VIP narxi", callback_data="setting_vip_price"))
    keyboard.row(types.InlineKeyboardButton("💵 Valyuta", callback_data="setting_valyuta"))
    keyboard.row(types.InlineKeyboardButton("🔒 Kontent himoyasi", callback_data="setting_content"))
    
    bot.reply_to(message, "<b>*️⃣ Birlamchi sozlamalar:</b>", reply_markup=keyboard, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data.startswith("setting_"))
def handle_setting_callback(callback: types.CallbackQuery):
    """Sozlamalar callback"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    setting_type = callback.data.replace("setting_", "")
    
    if setting_type == "vip_price":
        bot.edit_message_text("💰 VIP narxini kiriting (so'mda):", callback.message.chat.id, 
                             callback.message.message_id, reply_markup=None)
        set_step(user_id, "setting_vip_price")
    elif setting_type == "valyuta":
        bot.edit_message_text("💵 Valyuta nomini kiriting:\n\nNa'muna: so'm, $, rub", 
                             callback.message.chat.id, callback.message.message_id, reply_markup=None)
        set_step(user_id, "setting_valyuta")
    elif setting_type == "content":
        settings = get_settings()
        current = settings.get("content_protect", "false")
        new_value = "true" if current == "false" else "false"
        settings["content_protect"] = new_value
        save_settings(settings)
        status = "Yoqildi" if new_value == "true" else "O'chirildi"
        bot.edit_message_text(f"✅ Kontent himoyasi {status}!", callback.message.chat.id, 
                             callback.message.message_id)
    
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id).startswith("setting_"))
def handle_setting_input(message: types.Message):
    """Sozlamalar kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    step = get_step(user_id)
    settings = get_settings()
    
    if step == "setting_vip_price":
        if message.text.isdigit():
            settings["vip_price"] = int(message.text)
            save_settings(settings)
            bot.reply_to(message, f"✅ VIP narxi {message.text} so'mga o'zgartirildi!", 
                        reply_markup=get_admin_panel_keyboard())
        else:
            bot.reply_to(message, "❗ Faqat raqam kiriting!")
            return
    elif step == "setting_valyuta":
        settings["valyuta"] = message.text
        save_settings(settings)
        bot.reply_to(message, f"✅ Valyuta '{message.text}' ga o'zgartirildi!", 
                    reply_markup=get_admin_panel_keyboard())
    
    clear_step(user_id)

@bot.message_handler(func=lambda m: m.text == "🔎 Foydalanuvchini boshqarish")
def handle_user_management(message: types.Message):
    """Foydalanuvchini boshqarish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    bot.reply_to(message, "<b>Kerakli foydalanuvchining ID raqamini kiriting:</b>", 
                reply_markup=get_back_keyboard(), parse_mode='HTML')
    set_step(user_id, "user_management_id")

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "user_management_id")
def handle_user_id_input(message: types.Message):
    """Foydalanuvchi ID kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    if not message.text.isdigit():
        bot.reply_to(message, "❗ Faqat raqam kiriting!")
        return
    
    target_user_id = int(message.text)
    target_user = get_user(target_user_id)
    
    settings = get_settings()
    valyuta = settings.get("valyuta", "so'm")
    balance = target_user.get("balance", 0)
    referrals = target_user.get("referrals", 0)
    ban_status = target_user.get("ban", "unban")
    status = target_user.get("status", "Oddiy")
    
    vip_text = "💎 VIP ga qo'shish" if status == "Oddiy" else "❌ VIP dan olish"
    ban_text = "🔔 Banlash" if ban_status == "unban" else "🔕 Bandan olish"
    
    text = f"""<b>Foydalanuvchi topildi!

ID:</b> <a href='tg://user?id={target_user_id}'>{target_user_id}</a>
<b>Balans:</b> {balance} {valyuta}
<b>Takliflar:</b> {referrals} ta
<b>Status:</b> {status}
<b>Ban:</b> {ban_status}"""
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton(ban_text, callback_data=f"ban-{target_user_id}"))
    keyboard.row(types.InlineKeyboardButton(vip_text, callback_data=f"addvip-{target_user_id}"))
    keyboard.row(
        types.InlineKeyboardButton("➕ Pul qo'shish", callback_data=f"plus-{target_user_id}"),
        types.InlineKeyboardButton("➖ Pul ayirish", callback_data=f"minus-{target_user_id}")
    )
    
    bot.reply_to(message, text, reply_markup=keyboard, parse_mode='HTML')
    clear_step(user_id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("ban-") or c.data.startswith("addvip-") or 
                             c.data.startswith("plus-") or c.data.startswith("minus-"))
def handle_user_actions(callback: types.CallbackQuery):
    """Foydalanuvchi amallari"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    action, target_id = callback.data.split("-", 1)
    target_id = int(target_id)
    target_user = get_user(target_id)
    
    if action == "ban":
        ban_status = target_user.get("ban", "unban")
        new_ban = "ban" if ban_status == "unban" else "unban"
        update_user(target_id, {"ban": new_ban})
        status_text = "ban qilindi" if new_ban == "ban" else "bandan olindi"
        bot.answer_callback_query(callback.id, f"Foydalanuvchi {status_text}!")
        bot.edit_message_text(f"✅ <b>Foydalanuvchi {status_text}!</b>\n\nID: <code>{target_id}</code>", 
                             callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    
    elif action == "addvip":
        status = target_user.get("status", "Oddiy")
        if status == "Oddiy":
            vip_end = (datetime.now() + timedelta(days=30)).strftime("%d.%m.%Y %H:%M")
            update_user(target_id, {"status": "VIP", "vip_days": 30, "vip_end": vip_end})
            bot.answer_callback_query(callback.id, "VIP ga qo'shildi!")
            bot.edit_message_text(f"✅ <b>Foydalanuvchi VIP ga qo'shildi!</b>\n\nID: <code>{target_id}</code>", 
                                 callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
        else:
            update_user(target_id, {"status": "Oddiy", "vip_days": 0, "vip_end": ""})
            bot.answer_callback_query(callback.id, "VIP dan olindi!")
            bot.edit_message_text(f"✅ <b>Foydalanuvchi VIP dan olindi!</b>\n\nID: <code>{target_id}</code>", 
                                 callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    
    elif action == "plus":
        bot.edit_message_text(f"💰 Pul qo'shish\n\nFoydalanuvchi ID: <code>{target_id}</code>\n\nSummani kiriting:", 
                             callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
        set_step(user_id, f"add_money-{target_id}")
        bot.answer_callback_query(callback.id)
    
    elif action == "minus":
        bot.edit_message_text(f"💰 Pul ayirish\n\nFoydalanuvchi ID: <code>{target_id}</code>\n\nSummani kiriting:", 
                             callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
        set_step(user_id, f"remove_money-{target_id}")
        bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id).startswith("add_money-") or 
                     get_step(m.from_user.id).startswith("remove_money-"))
def handle_money_action(message: types.Message):
    """Pul qo'shish/ayirish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    step = get_step(user_id)
    action, target_id = step.split("-", 1)
    target_id = int(target_id)
    
    if not message.text.isdigit():
        bot.reply_to(message, "❗ Faqat raqam kiriting!")
        return
    
    amount = int(message.text)
    target_user = get_user(target_id)
    current_balance = target_user.get("balance", 0)
    
    if action == "add_money":
        new_balance = current_balance + amount
        update_user(target_id, {"balance": new_balance})
        bot.reply_to(message, f"✅ <b>{amount} so'm qo'shildi!</b>\n\nYangi balans: {new_balance}", 
                    reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
    else:
        new_balance = max(0, current_balance - amount)
        update_user(target_id, {"balance": new_balance})
        bot.reply_to(message, f"✅ <b>{amount} so'm ayirildi!</b>\n\nYangi balans: {new_balance}", 
                    reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
    
    clear_step(user_id)

@bot.message_handler(func=lambda m: m.text == "📢 Kanallar")
def handle_channels(message: types.Message):
    """Kanallar boshqaruvi"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(
        types.InlineKeyboardButton("➕ Oddiy (Obuna)", callback_data="add_normal_channel"),
        types.InlineKeyboardButton("🗑 O'chirish", callback_data="delete_normal_channel")
    )
    keyboard.row(
        types.InlineKeyboardButton("➕ Zayafka (Obuna)", callback_data="add_request_channel"),
        types.InlineKeyboardButton("🗑 O'chirish", callback_data="delete_request_channel")
    )
    keyboard.row(
        types.InlineKeyboardButton("➕ Anime (Post)", callback_data="add_anime_channel"),
        types.InlineKeyboardButton("🗑 O'chirish", callback_data="delete_anime_channel")
    )
    keyboard.row(types.InlineKeyboardButton("📃 Ro'yxat", callback_data="list_channels"))
    keyboard.row(types.InlineKeyboardButton("📱 Ijtimoiy tarmoq", callback_data="manage_social"))
    
    bot.reply_to(message, "<b>📢 Kanallar boshqaruvi:</b>", reply_markup=keyboard, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data == "add_normal_channel")
def handle_add_normal_channel(callback: types.CallbackQuery):
    """Oddiy kanal qo'shish"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    bot.edit_message_text("📨 <b>Oddiy majburiy obuna kanalini qo'shish</b>\n\nKanal username yoki ID sini yuboring\nNamuna: <code>@kanal_username</code> yoki <code>-1001234567890</code>", 
                         callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    set_step(user_id, "add_normal_channel")
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "add_request_channel")
def handle_add_request_channel(callback: types.CallbackQuery):
    """Zayafka kanal qo'shish"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    bot.edit_message_text("📨 <b>Zayafka kanalini qo'shish</b>\n\nKanal ID sini yuboring\nNamuna: <code>-1001234567890</code>", 
                         callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    set_step(user_id, "add_request_channel_id")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "add_normal_channel")
def handle_normal_channel_input(message: types.Message):
    """Oddiy kanal kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    channel = message.text.strip()
    
    # Kanal formatini tekshirish
    if not (channel.startswith("@") or channel.startswith("-100") or channel.lstrip("-").isdigit()):
        bot.reply_to(message, "❗ Noto'g'ri format! Kanal username (@kanal) yoki ID (-100...) kiriting.")
        return
    
    # Ijtimoiy tarmoq bilan birga qo'shish (obuna tekshirish shart emas)
    channels_data = get_channels_data()
    normal_channels = channels_data.get("normal_channels", [])
    
    if channel in normal_channels:
        bot.reply_to(message, "❗ Bu kanal allaqachon mavjud!")
        return
    
    normal_channels.append(channel)
    channels_data["normal_channels"] = normal_channels
    save_channels_data(channels_data)
    
    bot.reply_to(message, f"✅ <b>Oddiy kanal qo'shildi:</b> <code>{channel}</code>\n\n<i>Eslatma: Ijtimoiy tarmoq (Instagram/YouTube) qo'shish uchun 'Ijtimoiy tarmoq' bo'limidan foydalaning.</i>", 
                reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
    clear_step(user_id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "add_request_channel_id")
def handle_request_channel_id(message: types.Message):
    """Zayafka kanal ID kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    channel_id = message.text.strip()
    
    # ID ni tekshirish
    if not (channel_id.startswith("-100") or channel_id.startswith("@") or channel_id.lstrip("-").isdigit()):
        bot.reply_to(message, "❗ Noto'g'ri format! Kanal ID yoki username kiriting.")
        return
    
    step_data_file = f"step/{user_id}_request_channel.json"
    save_json(step_data_file, {"channel_id": channel_id})
    
    bot.reply_to(message, "🔗 <b>Kanal havolasini yuboring:</b>\n\nNamuna: <code>https://t.me/kanal_username</code>", 
                reply_markup=get_back_keyboard(), parse_mode='HTML')
    set_step(user_id, "add_request_channel_link")

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "add_request_channel_link")
def handle_request_channel_link(message: types.Message):
    """Zayafka kanal havolasi kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    channel_link = message.text.strip()
    if not (channel_link.startswith("https://t.me/") or channel_link.startswith("https://telegram.me/")):
        bot.reply_to(message, "❗ Noto'g'ri havola! Telegram havolasini kiriting.")
        return
    
    step_data_file = f"step/{user_id}_request_channel.json"
    step_data = load_json(step_data_file, {})
    channel_id = step_data.get("channel_id")
    
    if not channel_id:
        bot.reply_to(message, "❌ Xatolik! Qaytadan boshlang.")
        clear_step(user_id)
        return
    
    channels_data = get_channels_data()
    request_channels = channels_data.get("request_channels", [])
    
    # Kanal allaqachon mavjudligini tekshirish
    if any(ch.get("channel_id") == channel_id for ch in request_channels):
        bot.reply_to(message, "❗ Bu kanal allaqachon qo'shilgan!")
        clear_step(user_id)
        return
    
    request_channels.append({
        "channel_id": channel_id,
        "channel_link": channel_link
    })
    channels_data["request_channels"] = request_channels
    save_channels_data(channels_data)
    
    if os.path.exists(step_data_file):
        os.remove(step_data_file)
    
    bot.reply_to(message, f"✅ <b>Zayafka kanal qo'shildi!</b>\n\nID: <code>{channel_id}</code>\nHavola: {channel_link}", 
                reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
    clear_step(user_id)

@bot.callback_query_handler(func=lambda c: c.data == "add_anime_channel")
def handle_add_anime_channel(callback: types.CallbackQuery):
    """Anime kanal qo'shish"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    bot.edit_message_text("📨 <b>Anime kanalini qo'shish (Post uchun)</b>\n\nKanal username yoki ID sini yuboring\nNamuna: <code>@kanal_username</code> yoki <code>-1001234567890</code>", 
                         callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    set_step(user_id, "add_anime_channel")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "add_anime_channel")
def handle_anime_channel_input(message: types.Message):
    """Anime kanal kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    channel = message.text.strip()
    
    # Kanal formatini tekshirish
    if not (channel.startswith("@") or channel.startswith("-100") or channel.lstrip("-").isdigit()):
        bot.reply_to(message, "❗ Noto'g'ri format! Kanal username (@kanal) yoki ID (-100...) kiriting.")
        return
    
    os.makedirs("admin", exist_ok=True)
    
    # Mavjudligini tekshirish
    current_channels = []
    if os.path.exists("admin/anime_kanal.txt"):
        with open("admin/anime_kanal.txt", 'r', encoding='utf-8') as f:
            current_channels = [line.strip() for line in f.readlines() if line.strip()]
            
    if channel in current_channels:
         bot.reply_to(message, "❗ Bu kanal allaqachon mavjud!")
         return
         
    with open("admin/anime_kanal.txt", 'a', encoding='utf-8') as f:
        f.write(f"\n{channel}")
    
    bot.reply_to(message, f"✅ <b>Anime kanal qo'shildi:</b> <code>{channel}</code>\n\nBu kanaldan post tayyorlashda foydalaniladi.", 
                reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
    clear_step(user_id)

@bot.callback_query_handler(func=lambda c: c.data == "list_channels")
def handle_list_channels(callback: types.CallbackQuery):
    """Kanallar ro'yxati"""
    channels_data = get_channels_data()
    normal_channels = channels_data.get("normal_channels", [])
    request_channels = channels_data.get("request_channels", [])
    
    anime_channels = []
    if os.path.exists("admin/anime_kanal.txt"):
        with open("admin/anime_kanal.txt", 'r', encoding='utf-8') as f:
            anime_channels = [line.strip() for line in f.readlines() if line.strip()]
    
    if not normal_channels and not request_channels and not anime_channels:
        bot.edit_message_text("📃 Ro'yxatda kanal yo'q.", callback.message.chat.id, 
                             callback.message.message_id)
    else:
        text = "📃 <b>Kanallar ro'yxati:</b>\n\n"
        
        if normal_channels:
            text += "<b>📢 Oddiy kanallar (Majburiy obuna):</b>\n"
            for i, channel in enumerate(normal_channels, 1):
                text += f"{i}. <code>{channel}</code>\n"
            text += "\n"
        
        if request_channels:
            text += "<b>📨 Zayafka kanallar (Majburiy obuna):</b>\n"
            for i, ch_info in enumerate(request_channels, 1):
                text += f"{i}. ID: <code>{ch_info.get('channel_id')}</code>\n   Link: {ch_info.get('channel_link')}\n"
            text += "\n"
            
        if anime_channels:
            text += "<b>📤 Anime Kanallar (Post uchun):</b>\n"
            for i, channel in enumerate(anime_channels, 1):
                text += f"{i}. <code>{channel}</code>\n"
        
        bot.edit_message_text(text, callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data in ["delete_normal_channel", "delete_request_channel", "delete_anime_channel"])
def handle_delete_specific_channel(callback: types.CallbackQuery):
    """Aniq turdagi kanalni o'chirish"""
    channels_data = get_channels_data()
    keyboard = types.InlineKeyboardMarkup()
    has_items = False
    
    if callback.data == "delete_normal_channel":
        normal_channels = channels_data.get("normal_channels", [])
        if normal_channels:
            has_items = True
            for i, channel in enumerate(normal_channels):
                keyboard.row(types.InlineKeyboardButton(f"📢 {channel}", callback_data=f"del_normal_{i}"))
    
    elif callback.data == "delete_request_channel":
        request_channels = channels_data.get("request_channels", [])
        if request_channels:
            has_items = True
            for i, ch_info in enumerate(request_channels):
                keyboard.row(types.InlineKeyboardButton(f"📨 {ch_info.get('channel_id')}", callback_data=f"del_request_{i}"))
                
    elif callback.data == "delete_anime_channel":
        if os.path.exists("admin/anime_kanal.txt"):
            with open("admin/anime_kanal.txt", 'r', encoding='utf-8') as f:
                anime_channels = [line.strip() for line in f.readlines() if line.strip()]
            if anime_channels:
                has_items = True
                for i, channel in enumerate(anime_channels):
                    keyboard.row(types.InlineKeyboardButton(f"📤 {channel}", callback_data=f"del_anime_{i}"))

    if not has_items:
        bot.answer_callback_query(callback.id, "🗑 Ro'yxat bo'sh!", show_alert=True)
        return
    
    bot.edit_message_text("🗑 <b>O'chirmoqchi bo'lgan kanalni tanlang:</b>", 
                         callback.message.chat.id, callback.message.message_id, 
                         reply_markup=keyboard, parse_mode='HTML')
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("del_normal_") or c.data.startswith("del_request_") or c.data.startswith("del_anime_"))
def handle_confirm_delete_channel(callback: types.CallbackQuery):
    """Kanalni o'chirishni tasdiqlash"""
    channels_data = get_channels_data()
    
    if callback.data.startswith("del_normal_"):
        index = int(callback.data.replace("del_normal_", ""))
        normal_channels = channels_data.get("normal_channels", [])
        if 0 <= index < len(normal_channels):
            removed = normal_channels.pop(index)
            channels_data["normal_channels"] = normal_channels
            save_channels_data(channels_data)
            bot.edit_message_text(f"✅ <b>{removed}</b> kanali o'chirildi.", 
                                 callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    
    elif callback.data.startswith("del_request_"):
        index = int(callback.data.replace("del_request_", ""))
        request_channels = channels_data.get("request_channels", [])
        if 0 <= index < len(request_channels):
            removed = request_channels.pop(index)
            channels_data["request_channels"] = request_channels
            save_channels_data(channels_data)
            bot.edit_message_text(f"✅ <b>Zayafka kanal o'chirildi!</b>\n\nID: <code>{removed.get('channel_id')}</code>", 
                                 callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
                                 
    elif callback.data.startswith("del_anime_"):
        index = int(callback.data.replace("del_anime_", ""))
        anime_channels = []
        if os.path.exists("admin/anime_kanal.txt"):
            with open("admin/anime_kanal.txt", 'r', encoding='utf-8') as f:
                anime_channels = [line.strip() for line in f.readlines() if line.strip()]
        
        if 0 <= index < len(anime_channels):
            removed = anime_channels.pop(index)
            with open("admin/anime_kanal.txt", 'w', encoding='utf-8') as f:
                f.write('\n'.join(anime_channels))
            bot.edit_message_text(f"✅ <b>Anime kanal o'chirildi!</b>\n\n{removed}", 
                                 callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "manage_social")
def handle_manage_social(callback: types.CallbackQuery):
    """Ijtimoiy tarmoq boshqaruvi"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    social_data = get_social_data()
    keyboard = types.InlineKeyboardMarkup()
    
    # Instagram
    insta = social_data.get('instagram', '')
    insta_text = insta if insta else "Qo'shilmagan"
    keyboard.row(types.InlineKeyboardButton("✏️ Instagram", callback_data="edit_instagram"))
    if insta:
        keyboard.row(types.InlineKeyboardButton("🗑 Instagramni o'chirish", callback_data="del_social_instagram"))
        
    # YouTube
    yt = social_data.get('youtube', '')
    yt_text = yt if yt else "Qo'shilmagan"
    keyboard.row(types.InlineKeyboardButton("✏️ YouTube", callback_data="edit_youtube"))
    if yt:
        keyboard.row(types.InlineKeyboardButton("🗑 YouTubeni o'chirish", callback_data="del_social_youtube"))
    
    text = f"<b>📱 Ijtimoiy tarmoq:</b>\n\n"
    text += f"📸 Instagram: {insta_text}\n"
    text += f"📺 YouTube: {yt_text}"
    
    bot.edit_message_text(text, callback.message.chat.id, callback.message.message_id, 
                         reply_markup=keyboard, parse_mode='HTML')
    bot.answer_callback_query(callback.id)

@bot.message_handler(commands=['dev'])
@bot.message_handler(func=lambda m: m.text == "👨‍💻 Dasturchi")
def handle_developer(message: types.Message):
    """Dasturchi haqida ma'lumot"""
    text = """👨‍💻 <b>Dasturchi haqida ma'lumot:</b>

Salom! Men ushbu botning yaratuvchisiman. Quyida men va loyihalarim haqida qisqacha ma'lumot olishingiz mumkin:

👤 <b>Ismim:</b> TheCoderUz
🚀 <b>Yo'nalishim:</b> Backend / Frontend / Python / Flutter Dart
⏳ <b>Tajribam:</b> 3 yil
🛠 <b>Texnologiyalar:</b> Python (Telebot/Django), PostgreSQL

📢 <b>Kanalim:</b> <a href='https://t.me/thecoder_uz'>TheCoderUz</a>

📩 <b>Aloqa uchun:</b> @pirmatov010
Bot bo'yicha takliflar yoki hamkorlik masalalari bo'lsa, menga bemalol yozishingiz mumkin:
👉 <b>Admin:</b> @pirmatov010"""
    
    bot.reply_to(message, text, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data.startswith("check_sub"))
def handle_check_sub(callback: types.CallbackQuery):
        # Obuna tekshirish
        user_id = callback.from_user.id
        parts = callback.data.split("=")
        callback_key = parts[1] if len(parts) > 1 else None
        
        can_use, sub_message = joinchat(user_id, callback_key)
        if can_use:
            bot.delete_message(callback.message.chat.id, callback.message.message_id)
            # Agar callback_key bo'lsa, original funksiyani chaqirish kerak
            if callback_key and callback_key.isdigit():
                show_anime(callback.message.chat.id, int(callback_key), user_id)
            else:
                start_text = get_start_text(callback.from_user.first_name, user_id)
                bot.send_message(callback.message.chat.id, start_text, 
                               reply_markup=get_menu_keyboard(is_admin(user_id)), parse_mode='HTML')
        else:
            try:
                bot.edit_message_text(sub_message["text"], callback.message.chat.id, 
                                     callback.message.message_id, 
                                     reply_markup=sub_message["reply_markup"], parse_mode='HTML')
            except Exception as e:
                # Agar xabar o'zgarmagan bo'lsa (user hali ham obuna bo'lmagan)
                if "message is not modified" in str(e):
                    pass
                else:
                    print(f"Check sub error: {e}")
            
            # Userga bildirishnoma
            bot.answer_callback_query(callback.id, "❌ Hali barcha kanallarga obuna bo'lmadingiz!", show_alert=True)

@bot.callback_query_handler(func=lambda c: c.data == "edit_instagram" or c.data == "edit_youtube")
def handle_edit_social(callback: types.CallbackQuery):
    """Ijtimoiy tarmoq tahrirlash"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    if callback.data == "edit_instagram":
        bot.edit_message_text("📸 <b>Instagram havolasini kiriting:</b>\n\nNamuna: <code>https://www.instagram.com/username</code>", 
                             callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
        set_step(user_id, "edit_instagram")
    else:
        bot.edit_message_text("📺 <b>YouTube havolasini kiriting:</b>\n\nNamuna: <code>https://www.youtube.com/channel/...</code>", 
                             callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
        set_step(user_id, "edit_youtube")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "edit_instagram" or 
                     get_step(m.from_user.id) == "edit_youtube")
def handle_social_input(message: types.Message):
    """Ijtimoiy tarmoq havolasi kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    step = get_step(user_id)
    social_data = get_social_data()
    
    if step == "edit_instagram":
        if not (message.text.startswith("https://www.instagram.com/") or message.text.startswith("https://instagram.com/")):
            bot.reply_to(message, "❗ Noto'g'ri Instagram havolasi!")
            return
        social_data["instagram"] = message.text
        save_social_data(social_data)
        bot.reply_to(message, f"✅ Instagram havolasi qo'shildi!", reply_markup=get_admin_panel_keyboard())
    
    elif step == "edit_youtube":
        if not (message.text.startswith("https://www.youtube.com/") or message.text.startswith("https://youtu.be/")):
            bot.reply_to(message, "❗ Noto'g'ri YouTube havolasi!")
            return
        social_data["youtube"] = message.text
        save_social_data(social_data)
        bot.reply_to(message, f"✅ YouTube havolasi qo'shildi!", reply_markup=get_admin_panel_keyboard())
    
    clear_step(user_id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("del_social_"))
def handle_delete_social(callback: types.CallbackQuery):
    """Ijtimoiy tarmoqni o'chirish"""
    social_type = callback.data.replace("del_social_", "")
    social_data = get_social_data()
    
    if social_type in social_data:
        social_data[social_type] = ""
        save_social_data(social_data)
        bot.answer_callback_query(callback.id, f"{social_type.capitalize()} o'chirildi!")
        
        # Ekranni yangilash (qayta yuklash)
        handle_manage_social(callback)

@bot.message_handler(func=lambda m: m.text == "🤖 Bot holati")
def handle_bot_status(message: types.Message):
    """Bot holati"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    settings = get_settings()
    current_status = settings.get("bot_status", "Yoqilgan")
    new_status = "O'chirilgan" if current_status == "Yoqilgan" else "Yoqilgan"
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton(f"O'zgartirish ({new_status})", 
                                           callback_data=f"toggle_status_{new_status}"))
    keyboard.row(types.InlineKeyboardButton("◀️ Orqaga", callback_data="admin_back"))
    
    bot.reply_to(message, f"<b>Hozirgi holat:</b> {current_status}", reply_markup=keyboard, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data.startswith("toggle_status_"))
def handle_toggle_status(callback: types.CallbackQuery):
    """Bot holatini o'zgartirish"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    new_status = callback.data.replace("toggle_status_", "")
    settings = get_settings()
    settings["bot_status"] = new_status
    save_settings(settings)
    
    bot.edit_message_text(f"✅ Muvaffaqiyatli o'zgartirildi!\n\n<b>Yangi holat:</b> {new_status}", 
                         callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: m.text == "🎛 Tugmalar")
def handle_buttons(message: types.Message):
    """Tugmalar boshqaruvi"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    keyboard = types.InlineKeyboardMarkup()
    for i in range(1, 7):
        key_text = get_key(f"key{i}")
        keyboard.row(types.InlineKeyboardButton(f"✏️ {key_text}", callback_data=f"edit_key_{i}"))
    
    bot.reply_to(message, "<b>🎛 Tugmalar boshqaruvi:</b>\n\nTahrirlamoqchi bo'lgan tugmani tanlang:", 
                reply_markup=keyboard, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data.startswith("edit_key_"))
def handle_edit_key(callback: types.CallbackQuery):
    """Tugma tahrirlash"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    key_num = callback.data.replace("edit_key_", "")
    current_text = get_key(f"key{key_num}")
    
    bot.edit_message_text(f"✏️ <b>Yangi tugma matnini kiriting:</b>\n\nHozirgi: <code>{current_text}</code>", 
                         callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    set_step(user_id, f"edit_key_{key_num}")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id).startswith("edit_key_"))
def handle_key_input(message: types.Message):
    """Tugma matnini kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    step = get_step(user_id)
    key_num = step.replace("edit_key_", "")
    
    os.makedirs("tugma", exist_ok=True)
    with open(f"tugma/key{key_num}.txt", 'w', encoding='utf-8') as f:
        f.write(message.text)
    
    bot.reply_to(message, f"✅ Tugma yangilandi: <code>{message.text}</code>", 
                reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
    clear_step(user_id)

@bot.message_handler(func=lambda m: m.text == "📃 Matnlar")
def handle_texts(message: types.Message):
    """Matnlar boshqaruvi"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton("✏️ Start matni", callback_data="edit_text_start"))
    keyboard.row(types.InlineKeyboardButton("✏️ Qo'llanma", callback_data="edit_text_qollanma"))
    keyboard.row(types.InlineKeyboardButton("✏️ Homiylik", callback_data="edit_text_homiy"))
    
    bot.reply_to(message, "<b>📃 Matnlar boshqaruvi:</b>\n\nTahrirlamoqchi bo'lgan matnni tanlang:", 
                reply_markup=keyboard, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data.startswith("edit_text_"))
def handle_edit_text(callback: types.CallbackQuery):
    """Matn tahrirlash"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    text_type = callback.data.replace("edit_text_", "")
    text_names = {
        "start": "Start matni",
        "qollanma": "Qo'llanma",
        "homiy": "Homiylik"
    }
    
    current_text = ""
    if os.path.exists(f"matn/{text_type}.txt"):
        current_text = open(f"matn/{text_type}.txt", 'r', encoding='utf-8').read()
    
    bot.edit_message_text(f"✏️ <b>{text_names.get(text_type, text_type)} yangi matnini kiriting:</b>\n\nHozirgi:\n<code>{current_text[:100]}...</code>", 
                         callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    set_step(user_id, f"edit_text_{text_type}")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id).startswith("edit_text_"))
def handle_text_input(message: types.Message):
    """Matn kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    step = get_step(user_id)
    text_type = step.replace("edit_text_", "")
    
    os.makedirs("matn", exist_ok=True)
    with open(f"matn/{text_type}.txt", 'w', encoding='utf-8') as f:
        f.write(message.text)
    
    bot.reply_to(message, f"✅ Matn yangilandi!", reply_markup=get_admin_panel_keyboard())
    clear_step(user_id)

@bot.message_handler(func=lambda m: m.text == "📋 Adminlar")
def handle_admins(message: types.Message):
    """Adminlar boshqaruvi"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton("➕ Admin qo'shish", callback_data="add_admin"))
    keyboard.row(types.InlineKeyboardButton("📃 Ro'yxat", callback_data="list_admins"))
    keyboard.row(types.InlineKeyboardButton("🗑 O'chirish", callback_data="remove_admin"))
    
    bot.reply_to(message, "<b>📋 Adminlar boshqaruvi:</b>", reply_markup=keyboard, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data == "add_admin")
def handle_add_admin(callback: types.CallbackQuery):
    """Admin qo'shish"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    bot.edit_message_text("👤 Yangi admin ID raqamini kiriting:", 
                         callback.message.chat.id, callback.message.message_id)
    set_step(user_id, "add_admin")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "add_admin")
def handle_admin_id_input(message: types.Message):
    """Admin ID kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    if not message.text.isdigit():
        bot.reply_to(message, "❗ Faqat raqam kiriting!")
        return
    
    new_admin_id = int(message.text)
    
    # Asosiy adminni qo'shish mumkin emas
    if new_admin_id == int(ADMIN_ID):
        bot.reply_to(message, "❗ Bu asosiy admin, qo'shish shart emas!")
        return
    
    if is_admin(new_admin_id):
        bot.reply_to(message, "❗ Bu admin allaqachon ro'yxatda!")
        return
    
    # Adminlar ro'yxatini faylda saqlash
    os.makedirs("admin", exist_ok=True)
    admins = []
    
    # Faylni to'liq o'qish va listni shakllantirish
    if os.path.exists("admin/admins.txt"):
        try:
            with open("admin/admins.txt", 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if content:
                    admins = [ad.strip() for ad in content.split('\n') if ad.strip().isdigit()]
        except:
            admins = []
    
    # Yangi adminni qo'shish
    if str(new_admin_id) not in admins:
        admins.append(str(new_admin_id))
        with open("admin/admins.txt", 'w', encoding='utf-8') as f:
            f.write('\n'.join(admins))
        # Admin IDs ro'yxatini yangilash
        refresh_admin_ids()
        bot.reply_to(message, f"✅ <b>Admin qo'shildi!</b>\n\nID: <code>{new_admin_id}</code>", 
                    reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
    else:
        bot.reply_to(message, "❗ Bu admin allaqachon ro'yxatda!")
    
    clear_step(user_id)

@bot.callback_query_handler(func=lambda c: c.data == "list_admins")
def handle_list_admins(callback: types.CallbackQuery):
    """Adminlar ro'yxati"""
    admins_list = get_admin_ids()
    if os.path.exists("admin/admins.txt"):
        with open("admin/admins.txt", 'r', encoding='utf-8') as f:
            extra_admins = [int(ad.strip()) for ad in f.read().strip().split('\n') if ad.strip().isdigit()]
            admins_list.extend(extra_admins)
    
    if not admins_list:
        bot.edit_message_text("📃 Adminlar ro'yxati bo'sh.", callback.message.chat.id, 
                             callback.message.message_id)
    else:
        text = "📃 <b>Adminlar ro'yxati:</b>\n\n"
        for i, admin_id in enumerate(admins_list, 1):
            text += f"{i}. <code>{admin_id}</code>\n"
        bot.edit_message_text(text, callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
    bot.answer_callback_query(callback.id)

@bot.callback_query_handler(func=lambda c: c.data == "remove_admin")
def handle_remove_admin(callback: types.CallbackQuery):
    """Admin o'chirish"""
    bot.edit_message_text("👤 O'chirmoqchi bo'lgan admin ID raqamini kiriting:", 
                         callback.message.chat.id, callback.message.message_id)
    set_step(callback.from_user.id, "remove_admin")
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id) == "remove_admin")
def handle_remove_admin_id(message: types.Message):
    """Admin ID kiritish (o'chirish uchun)"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    if not message.text.isdigit():
        bot.reply_to(message, "❗ Faqat raqam kiriting!")
        return
    
    remove_id = int(message.text)
    
    # Asosiy adminni o'chirib bo'lmaydi
    if remove_id == int(ADMIN_ID):
        bot.reply_to(message, "❗ Asosiy adminni o'chirib bo'lmaydi!")
        return
    
    # ADMIN_IDS ichida bo'lsa ham o'chirib bo'lmaydi (asosiy adminlar)
    if remove_id in [int(ADMIN_ID), 8201154770]:
        bot.reply_to(message, "❗ Bu admin o'chirib bo'lmaydi!")
        return
    
    if os.path.exists("admin/admins.txt"):
        with open("admin/admins.txt", 'r', encoding='utf-8') as f:
            content = f.read().strip()
            admins = [ad.strip() for ad in content.split('\n') if ad.strip()] if content else []
        
        if str(remove_id) in admins:
            admins.remove(str(remove_id))
            with open("admin/admins.txt", 'w', encoding='utf-8') as f:
                f.write('\n'.join(admins))
            # Admin IDs ro'yxatini yangilash
            refresh_admin_ids()
            bot.reply_to(message, f"✅ <b>Admin o'chirildi!</b>\n\nID: <code>{remove_id}</code>", 
                        reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
        else:
            bot.reply_to(message, "❗ Bu admin ro'yxatda topilmadi!")
    else:
        bot.reply_to(message, "❗ Adminlar ro'yxati bo'sh!")
    
    clear_step(user_id)

@bot.message_handler(func=lambda m: m.text == "💳 Hamyonlar")
def handle_wallets(message: types.Message):
    """Hamyonlar boshqaruvi"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    # To'lov tizimlari ro'yxati
    if os.path.exists("tizim/turi.txt"):
        with open("tizim/turi.txt", 'r', encoding='utf-8') as f:
            payment_types = [line.strip() for line in f.readlines() if line.strip()]
    else:
        payment_types = []
    
    keyboard = types.InlineKeyboardMarkup()
    if payment_types:
        for ptype in payment_types:
            keyboard.row(types.InlineKeyboardButton(f"✏️ {ptype}", callback_data=f"edit_wallet_{ptype}"))
            keyboard.row(types.InlineKeyboardButton(f"🗑 {ptype} ni o'chirish", callback_data=f"del_wallet_{ptype}"))
    
    keyboard.row(types.InlineKeyboardButton("➕ Yangi to'lov tizimi qo'shish", callback_data="add_wallet"))
    
    bot.reply_to(message, "<b>💳 Hamyonlar boshqaruvi:</b>", reply_markup=keyboard, parse_mode='HTML')

@bot.callback_query_handler(func=lambda c: c.data == "add_wallet" or c.data.startswith("edit_wallet_") or c.data.startswith("del_wallet_"))
def handle_wallet_actions(callback: types.CallbackQuery):
    """Hamyon amallari"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    if callback.data == "add_wallet":
        bot.edit_message_text("💳 To'lov tizimi nomini kiriting:", 
                             callback.message.chat.id, callback.message.message_id)
        set_step(user_id, "add_wallet_name")
    elif callback.data.startswith("del_wallet_"):
        wallet_name = callback.data.replace("del_wallet_", "")
        # To'lov tizimini o'chirish
        if os.path.exists("tizim/turi.txt"):
            with open("tizim/turi.txt", 'r', encoding='utf-8') as f:
                types_list = [line.strip() for line in f.readlines() if line.strip()]
            if wallet_name in types_list:
                types_list.remove(wallet_name)
                with open("tizim/turi.txt", 'w', encoding='utf-8') as f:
                    f.write('\n'.join(types_list))
                bot.edit_message_text(f"✅ <b>{wallet_name}</b> to'lov tizimi o'chirildi!", 
                                     callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
            else:
                bot.edit_message_text("❗ To'lov tizimi topilmadi!", 
                                     callback.message.chat.id, callback.message.message_id)
    else:
        wallet_name = callback.data.replace("edit_wallet_", "")
        bot.edit_message_text(f"✏️ <b>{wallet_name}</b> hamyon raqamini kiriting:", 
                             callback.message.chat.id, callback.message.message_id, parse_mode='HTML')
        set_step(user_id, f"edit_wallet_{wallet_name}")
    
    bot.answer_callback_query(callback.id)

@bot.message_handler(func=lambda m: get_step(m.from_user.id).startswith("add_wallet") or 
                     get_step(m.from_user.id).startswith("edit_wallet_"))
def handle_wallet_input(message: types.Message):
    """Hamyon ma'lumotlari kiritish"""
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    if message.text == "◀️ Orqaga":
        bot.reply_to(message, "Bekor qilindi", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
        return
    
    step = get_step(user_id)
    
    if step == "add_wallet_name":
        wallet_name = message.text
        os.makedirs(f"tizim/{wallet_name}", exist_ok=True)
        
        if os.path.exists("tizim/turi.txt"):
            with open("tizim/turi.txt", 'a', encoding='utf-8') as f:
                f.write(f"\n{wallet_name}")
        else:
            with open("tizim/turi.txt", 'w', encoding='utf-8') as f:
                f.write(wallet_name)
        
        bot.reply_to(message, f"💰 <b>{wallet_name}</b> hamyon raqamini kiriting:", 
                    reply_markup=get_back_keyboard(), parse_mode='HTML')
        set_step(user_id, f"add_wallet_number_{wallet_name}")
    elif step.startswith("add_wallet_number_"):
        wallet_name = step.replace("add_wallet_number_", "")
        wallet_number = message.text
        with open(f"tizim/{wallet_name}/wallet.txt", 'w', encoding='utf-8') as f:
            f.write(wallet_number)
        bot.reply_to(message, f"✅ To'lov tizimi qo'shildi!", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)
    elif step.startswith("edit_wallet_"):
        wallet_name = step.replace("edit_wallet_", "")
        wallet_number = message.text
        os.makedirs(f"tizim/{wallet_name}", exist_ok=True)
        with open(f"tizim/{wallet_name}/wallet.txt", 'w', encoding='utf-8') as f:
            f.write(wallet_number)
        bot.reply_to(message, f"✅ Hamyon yangilandi!", reply_markup=get_admin_panel_keyboard())
        clear_step(user_id)

@bot.callback_query_handler(func=lambda c: c.data == "admin_back")
def handle_admin_back(callback: types.CallbackQuery):
    """Admin panelga qaytish"""
    user_id = callback.from_user.id
    if not is_admin(user_id):
        return
    
    bot.delete_message(callback.message.chat.id, callback.message.message_id)
    bot.send_message(callback.message.chat.id, "<b>Admin paneliga xush kelibsiz!</b>", 
                    reply_markup=get_admin_panel_keyboard(), parse_mode='HTML')
    bot.answer_callback_query(callback.id)

# ============== VIP CRON JOB ==============

def update_vip_status():
    """VIP statuslarini yangilash"""
    try:
        users = get_users()
        if not isinstance(users, dict):
            return
        
        updated = False
        
        for user_id_str, user in users.items():
            if not isinstance(user, dict):
                continue
                
            if user.get("status") == "VIP":
                vip_days = user.get("vip_days", 0)
                vip_end = user.get("vip_end", "")
                
                # VIP muddati tekshirish
                if vip_end:
                    try:
                        end_date = datetime.strptime(vip_end, "%d.%m.%Y %H:%M")
                        if datetime.now() > end_date:
                            # VIP muddati tugagan
                            users[user_id_str]["status"] = "Oddiy"
                            users[user_id_str]["vip_days"] = 0
                            updated = True
                    except:
                        pass
                elif vip_days > 0:
                    # VIP muddati tugaganga o'xshaydi (bu yerda cron job kerak, keyingi versiyada qo'shiladi)
                    pass
        
        if updated:
            save_users(users)
    except Exception as e:
        print(f"VIP status yangilashda xatolik: {e}")


# ======================================
#  Botni va Serverni ishga tushrsh

def run_bot():
    bot.polling(non_stop=True)

if __name__ == "__main__":
    threading.Thread(target=run_bot).start()
    app.run(host="0.0.0.0", port=5000, debug=True)
