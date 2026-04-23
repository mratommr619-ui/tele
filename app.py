import os
import time
import asyncio
import sys
import subprocess
from datetime import datetime
from threading import Thread
from flask import Flask, render_template, request, redirect, url_for, flash

# --- 1. AUTO UPDATE YT-DLP ---
def update_ytdlp():
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"])
    except: pass

update_ytdlp()

# --- 2. CONFIG ---
API_ID = 36969505
API_HASH = 'f129bfcfe08725b285d2a1938fc18380'
API_TOKEN = '8797071531:AAFqKDHpPt6fsY-XRjOG-2VT3M0Xtp3ITwU'
ADMIN_ID = 1715890141

# Firebase Setup
import firebase_admin
from firebase_admin import credentials, db
cred = credentials.Certificate("firebase-key.json")
firebase_admin.initialize_app(cred, {
    'databaseURL': 'https://tele-2da78-default-rtdb.asia-southeast1.firebasedatabase.app/' 
})
users_ref = db.reference('users')
logs_ref = db.reference('revenue_logs')

from telethon import TelegramClient, events, Button
from yt_dlp import YoutubeDL

app = Flask(__name__)
app.secret_key = "universal_super_key_fixed"
user_temp_url = {}

# --- 3. DATABASE LOGIC (Auto-Downgrade) ---
def get_user(uid):
    user = users_ref.child(str(uid)).get()
    if not user: return None
    
    tier = user.get('tier', 'free')
    expiry_str = user.get('expiry_date', '')

    if tier != 'free' and expiry_str:
        try:
            expiry_date = datetime.strptime(expiry_str, '%Y-%m-%d')
            if datetime.now() > expiry_date:
                users_ref.child(str(uid)).update({'tier': 'free', 'expiry_date': ''})
                user['tier'] = 'free'
                user['expiry_date'] = ''
        except: pass
    return user

def init_user(uid):
    if not get_user(uid):
        users_ref.child(str(uid)).set({
            'user_id': uid, 'tier': 'free', 'lang': 'en', 'expiry_date': '',
            'daily_count': 0, 'created_at': datetime.now().strftime('%Y-%m-%d'),
            'last_download_date': datetime.now().strftime('%Y-%m-%d')
        })

# --- 4. KEYBOARDS ---
def main_menu_btns(lang):
    if lang == 'my':
        return [[Button.text("👤 ကျွန်ုပ်၏ Profile", resize=True), Button.text("💎 Premium ဝယ်ယူရန်")],
                [Button.text("🌐 ဘာသာစကား (Language)")]]
    return [[Button.text("👤 My Profile", resize=True), Button.text("💎 Buy Premium")],
            [Button.text("🌐 Language")]]

# --- 5. LIMIT LOGIC ---
def can_download(uid):
    u = get_user(uid)
    if not u: return False, "Error"
    tier = u['tier']
    if tier == 'gold': return True, "" 
    today = datetime.now().strftime('%Y-%m-%d')
    if u.get('last_download_date') != today:
        users_ref.child(str(uid)).update({'daily_count': 0, 'last_download_date': today})
        u = get_user(uid)
    limit = 10 if tier == 'silver' else 2
    if u['daily_count'] >= limit:
        msg = f"⚠️ {tier.upper()} User များအတွက် တစ်ရက်လျှင် {limit} ခုသာ ဒေါင်းလုဒ်ရပါမည်။" if u['lang'] == 'my' else f"⚠️ Daily limit is {limit} for {tier.upper()} users."
        return False, msg
    return True, ""

# --- 6. BOT HANDLERS ---
client = TelegramClient('bot_session', API_ID, API_HASH).start(bot_token=API_TOKEN)

@client.on(events.NewMessage(pattern='/start'))
async def start(event):
    uid = event.sender_id
    init_user(uid)
    markup = [[Button.inline("မြန်မာ 🇲🇲", b"sl_my"), Button.inline("English 🇺🇸", b"sl_en")]]
    await event.respond("Please select language / ဘာသာစကားရွေးချယ်ပါ", buttons=markup)

@client.on(events.CallbackQuery(pattern=b'sl_'))
async def set_lang(event):
    lang = event.data.decode().split('_')[1]
    uid = event.sender_id
    users_ref.child(str(uid)).update({'lang': lang})
    await event.edit("✅ အဆင်သင့်ဖြစ်ပါပြီ။" if lang == 'my' else "✅ Bot is ready!", buttons=main_menu_btns(lang))

@client.on(events.NewMessage)
async def handle_text(event):
    if event.text.startswith('/'): return
    uid = event.sender_id
    u = get_user(uid)
    if not u: return
    lang = u['lang']

    if event.text in ["👤 My Profile", "👤 ကျွန်ုပ်၏ Profile"]:
        limit_val = "10" if u['tier'] == 'silver' else ("Unlimited" if u['tier'] == 'gold' else "2")
        exp = u['expiry_date'] if u['expiry_date'] else ("သက်တမ်းမရှိ" if lang == 'my' else "No Active Plan")
        msg = f"👤 **Profile**\n🆔 ID: `{uid}`\n⭐ Plan: {u['tier'].upper()}\n📅 Expiry: {exp}\n📥 Today: {u['daily_count']}/{limit_val}"
        await event.respond(msg)

    elif event.text in ["💎 Buy Premium", "💎 Premium ဝယ်ယူရန်"]:
        if lang == 'my':
            pay_msg = f"""💎 **Premium Upgrade Plans**
━━━━━━━━━━━━━━━━━━
   ** FREE PLAN **
• တစ်ရက်လျှင် ၂ ခု ဒေါင်းနိုင်မည်။
• ဗီဒီယိုတစ်ခုစီ၏ အနိမ့်ဆုံး Quality သာ ရွေးချယ်နိုင်မည်။
• သက်တမ်း မရှိ (အမြဲတမ်း)။

🥈 **SILVER PLAN - 3,000 MMK (or) 1$ with any Crypto**
• တစ်ရက်လျှင် ၁၀ ခု ဒေါင်းနိုင်မည်။
• HD / 4K Quality အကုန်ရွေးချယ်နိုင်မည်။
• သက်တမ်း ၃၀ ရက်။

🥇 **GOLD PLAN - 5,000 MMK (or) 1.5$ with any Crypto**
• Unlimited (ကန့်သတ်ချက်မရှိ) ဒေါင်းနိုင်မည်။
• HD / 4K Quality အကုန်ရွေးချယ်နိုင်မည်။
• သက်တမ်း ၃၀ ရက်။

💳 **ငွေပေးချေရန်နည်းလမ်းများ**
💰 KBZPay/AYAPay: `09695616691` (Thet Oo)
🌐 BEP20: `0x56824c51be35937da7E60a6223E82cD1795984cC`

⚠️ **မှတ်ချက်:** Note တွင် သင်၏ ID: `{uid}` ကို မဖြစ်မနေထည့်ပေးပါ။
━━━━━━━━━━━━━━━━━━"""
        else:
            pay_msg = f"""💎 **Premium Upgrade Plans**
━━━━━━━━━━━━━━━━━━
   ** FREE PLAN **
• 2 downloads per day.
• Lowest quality available only.
• No Expiry (Lifetime).

🥈 **SILVER PLAN - 3,000 MMK (or) 1$ with any Crypto**
• 10 downloads per day.
• HD / 4K Quality available.
• 30 Days Validity.

🥇 **GOLD PLAN - 5,000 MMK (or) 1.5$ with any Crypto**
• Unlimited downloads.
• HD / 4K Quality available.
• 30 Days Validity.

💳 **Payment Methods**
💰 KBZPay/AYAPay: `09695616691` (Thet Oo)
🌐 BEP20: `0x56824c51be35937da7E60a6223E82cD1795984cC`

⚠️ **Note:** Please include your ID: `{uid}` in the payment note.
━━━━━━━━━━━━━━━━━━"""
        await event.respond(pay_msg)

    elif event.text in ["🌐 Language", "🌐 ဘာသာစကား (Language)"]:
        await start(event)

    elif event.text.startswith('http'):
        user_temp_url[uid] = event.text
        try:
            with YoutubeDL({'quiet': True}) as ydl:
                info = ydl.extract_info(event.text, download=False)
                formats = [f for f in info.get('formats', []) if f.get('height')]
                formats.sort(key=lambda x: x['height'])
                
                lowest_h = formats[0]['height'] if formats else None
                buttons = []
                seen_heights = set()

                for f in reversed(formats):
                    h = f.get('height')
                    if h not in seen_heights:
                        seen_heights.add(h)
                        size_mb = f"{(f.get('filesize') or f.get('filesize_approx') or 0) / (1024*1024):.1f} MB"
                        if u['tier'] != 'free' or h == lowest_h:
                            icon = "🎬"
                        else:
                            icon = "🔒"
                        buttons.append([Button.inline(f"{icon} {h}p - ({size_mb})", f"dl_{h}_{uid}")])
                await event.respond(f"🎥 **{info.get('title')[:50]}**", buttons=buttons)
        except: await event.respond("❌ Link Error!")

@client.on(events.CallbackQuery(pattern=b'dl_'))
async def process_dl(event):
    _, res, uid = event.data.decode().split('_'); uid = int(uid); u = get_user(uid)
    
    try:
        with YoutubeDL({'quiet': True}) as ydl:
            info = ydl.extract_info(user_temp_url[uid], download=False)
            all_h = sorted([f.get('height') for f in info.get('formats', []) if f.get('height')])
            if u['tier'] == 'free' and int(res) != all_h[0]:
                await event.answer("🔒 Premium ဝယ်ယူရန် လိုအပ်ပါသည်။" if u['lang'] == 'my' else "🔒 Premium required.", alert=True); return
    except: pass

    allowed, error_msg = can_download(uid)
    if not allowed: await event.answer(error_msg, alert=True); return
    
    wait_msg = await event.edit("🚀 Starting download...")
    path = f"downloads/{uid}_{int(time.time())}.mp4"
    if not os.path.exists('downloads'): os.makedirs('downloads')
    
    try:
        ydl_opts = {'format': f'bestvideo[height<={res}]+bestaudio/best', 'outtmpl': path, 'merge_output_format': 'mp4', 'quiet': True}
        with YoutubeDL(ydl_opts) as ydl: ydl.download([user_temp_url[uid]])
        await wait_msg.edit("⬆️ Uploading to Telegram...")
        await client.send_file(event.chat_id, path, caption=f"✅ {res}p Complete.", supports_streaming=True)
        os.remove(path)
        users_ref.child(str(uid)).update({'daily_count': u['daily_count'] + 1})
        await wait_msg.delete()
    except Exception as e: await event.respond(f"❌ Error: {e}")

# --- 7. FLASK DASHBOARD ---
@app.route('/')
def index():
    all_users = users_ref.get() or {}
    stats = {'total': len(all_users), 'silver': 0, 'gold': 0, 'revenue': 0}
    user_list = []
    date_counts = {}
    for uid, data in all_users.items():
        data['user_id'] = uid
        user_list.append(data)
        tier = data.get('tier', 'free').lower()
        if tier == 'silver': stats['silver'] += 1; stats['revenue'] += 3000
        elif tier == 'gold': stats['gold'] += 1; stats['revenue'] += 5000
        c_date = data.get('created_at', 'Unknown')
        date_counts[c_date] = date_counts.get(c_date, 0) + 1
    chart_labels = sorted(date_counts.keys())[-7:]
    chart_data = [date_counts[d] for d in chart_labels]
    rev_logs = logs_ref.order_by_key().limit_to_last(10).get() or {}
    rev_list = sorted(rev_logs.values(), key=lambda x: x['date'], reverse=True) if rev_logs else []
    return render_template('index.html', users=user_list, stats=stats, chart_labels=chart_labels, chart_data=chart_data, revenue_logs=rev_list)

@app.route('/edit/<int:uid>', methods=['POST'])
def edit_user(uid):
    tier, exp = request.form.get('tier'), request.form.get('expiry_date')
    u = get_user(uid)
    if u and u.get('tier') != tier:
        amt = 3000 if tier == 'silver' else (5000 if tier == 'gold' else 0)
        if amt > 0:
            logs_ref.push({'date': datetime.now().strftime('%Y-%m-%d %H:%M'), 'user_id': uid, 'amount': amt, 'plan': tier.upper()})
    users_ref.child(str(uid)).update({'tier': tier, 'expiry_date': exp})
    return redirect(url_for('index'))

if __name__ == '__main__':
    Thread(target=lambda: app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)).start()
    client.run_until_disconnected()
