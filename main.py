import os
import json
import asyncio
import random
import threading
import time
import discord
import requests
from discord.ext import commands
intents = discord.Intents.default()
intents.message_content = True

MAIN_TOKEN_FILE = "main_token.txt"
ALT_TOKENS_FILE = "alt_tokens.txt"
WORDS_FILE = "words.txt"

is_spamming = False # متغير عشان نوقف السبام

def read_lines(path):
    if not os.path.exists(path): return []
    with open(path, "r", encoding="utf-8") as f:
        return [l.strip() for l in f if l.strip()]

def load_main_token():
    if not os.path.exists(MAIN_TOKEN_FILE): return None
    with open(MAIN_TOKEN_FILE, "r", encoding="utf-8") as f:
        return f.read().strip()

def save_words(words):
    with open(WORDS_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(words) + "\n")

words_cache = read_lines(WORDS_FILE)

# ==========================================
#            إدارة الحسابات الاحتياطية
# ==========================================
class AltManager:
    def __init__(self, tokens):
        self.tokens = tokens
        self.clients = {}
        self.ready = {}

    async def start_all(self):
        if not self.tokens: return
        print(f"[i] جاري تشغيل {len(self.tokens)} حساب احتياطي...")
        for t in self.tokens:
            asyncio.create_task(self._run_alt(t))

    async def _run_alt(self, token):
        while True:
            client = discord.Client()
            self.clients[token] = client
            self.ready[token] = False

            @client.event
            async def on_ready():
                self.ready[token] = True
                print(f"[+] احتياطي جاهز: {client.user}")

            try:
                await client.start(token)
            except Exception:
                self.ready[token] = False
                await asyncio.sleep(10)

    async def spam_channel(self, channel_id, content):
        for token, client in list(self.clients.items()):
            if not self.ready.get(token): continue
            try:
                channel = client.get_channel(channel_id)
                if not channel: channel = await client.fetch_channel(channel_id)
                if channel:
                    await channel.send(content)
                    await asyncio.sleep(0.15)
            except: pass

    async def join_invite(self, invite_code):
        success = 0
        for token, client in list(self.clients.items()):
            if not self.ready.get(token): continue
            try:
                invite = await client.fetch_invite(invite_code)
                if invite:
                    await invite.accept()
                    success += 1
                    await asyncio.sleep(1.5)
            except: pass
        return success

    # ------ الأوامر الجديدة ------
    async def rename_all(self, new_name):
        count = 0
        for token, client in list(self.clients.items()):
            if not self.ready.get(token): continue
            try:
                await client.user.edit(username=new_name)
                count += 1
                await asyncio.sleep(1) # تأخير لتجنب الحظر
            except: pass
        return count

    async def copy_avatar(self, avatar_url):
        count = 0
        # تحميل الصورة
        try:
            img_data = requests.get(avatar_url).content
        except:
            return 0

        for token, client in list(self.clients.items()):
            if not self.ready.get(token): continue
            try:
                await client.user.edit(avatar=img_data)
                count += 1
                await asyncio.sleep(1)
            except: pass
        return count

    async def leave_all(self):
        count = 0
        for token, client in list(self.clients.items()):
            if not self.ready.get(token): continue
            for guild in list(client.guilds):
                try:
                    await guild.leave()
                    count += 1
                    await asyncio.sleep(1.5) # تأخير عشان ميعملش سبام
                except: pass
        return count

# ==========================================
#            الحساب الرئيسي
# ==========================================
MAIN_TOKEN = load_main_token()
if not MAIN_TOKEN: exit(1)

main_client = commands.Bot(command_prefix="+", self_bot=True, help_command=None, intents=intents)
alt_mgr = AltManager(read_lines(ALT_TOKENS_FILE))

def build_mentions(message):
    return " ".join(f"<@{u.id}>" for u in message.mentions)

# دالة المسح الآمن
async def delete_msg(ctx):
    try: await ctx.message.delete()
    except: pass

async def spam_loop(channel, mention_str, use_alt=True, use_main=True):
    global is_spamming
    is_spamming = True
    while is_spamming:
        word = random.choice(words_cache) if words_cache else "test"
        content = f"{mention_str} {word}".strip()

        if use_alt:
            await alt_mgr.spam_channel(channel.id, content)

        if use_main:
            try:
                await channel.send(content)
            except: pass

        await asyncio.sleep(0.3)

def run_main_bot():
    while True:
        try:
            main_client.run(MAIN_TOKEN)
        except Exception:
            time.sleep(10)

@main_client.event
async def on_ready():
    print("=" * 50)
    print(f"[✓] الحساب الرئيسي: {main_client.user}")
    print("[✓] جاهز.")
    await alt_mgr.start_all()

# ==========================================
#            الأوامر
# ==========================================
@main_client.command(name="help")
async def help_cmd(ctx):
    await delete_msg(ctx)
    text = (
        "**📜 قائمة الأوامر:**\n"
        "`+kepa [@mentions]` — سبام احتياطي\n"
        "`+kep [@mentions]` — سبام كلي\n"
        "`+stop` — إيقاف السبام فوراً\n"
        "`+join link` — الدخول لسيرفر\n"
        "`+leave` — الخروج من كل السيرفرات\n"
        "`+rename اسم` — تغيير أسماء الاحتياطية\n"
        "`+copyavatar @mention` — نسخ صورة شخص\n"
        "`+addw` / `+deletw` / `+words`"
    )
    await ctx.send(text)

@main_client.command(name="stop")
async def stop_cmd(ctx):
    await delete_msg(ctx)
    global is_spamming
    is_spamming = False
    await ctx.send("🛑 **تم إيقاف كل عمليات السبام.**")

@main_client.command(name="kepa")
async def kepa_cmd(ctx):
    await delete_msg(ctx)
    if not words_cache: return await ctx.send("❌ مفيش كلمات.")
    await ctx.send("🚀 بدء السبام (احتياطي)...")
    asyncio.create_task(spam_loop(ctx.channel, build_mentions(ctx.message), use_alt=True, use_main=False))

@main_client.command(name="kep")
async def kep_cmd(ctx):
    await delete_msg(ctx)
    if not words_cache: return await ctx.send("❌ مفيش كلمات.")
    await ctx.send("🚀 بدء السبام (كلي)...")
    asyncio.create_task(spam_loop(ctx.channel, build_mentions(ctx.message), use_alt=True, use_main=True))

@main_client.command(name="join")
async def join_cmd(ctx, link: str = None):
    await delete_msg(ctx)
    if not link: return await ctx.send("❌ استخدم: `+join https://discord.gg/xxxxx`")
    code = link.strip().split("/")[-1].split("?")[0]
    count = await alt_mgr.join_invite(code)
    await ctx.send(f"✅ دخلوا: {count}")

@main_client.command(name="rename")
async def rename_cmd(ctx, *, name: str = None):
    await delete_msg(ctx)
    if not name: return await ctx.send("❌ اكتب الاسم الجديد.")
    msg = await ctx.send(f"🔄 جاري تغيير أسماء الحسابات لـ `{name}`...")
    count = await alt_mgr.rename_all(name)
    await msg.edit(content=f"✅ تم تغيير اسم {count} حساب.")

@main_client.command(name="copyavatar")
async def copyavatar_cmd(ctx):
    await delete_msg(ctx)
    if not ctx.message.mentions: return await ctx.send("❌ اعمل منشن للشخص.")
    target_user = ctx.message.mentions[0]
    avatar_url = target_user.display_avatar.url
    
    msg = await ctx.send("🔄 جاري نسخ الصورة للحسابات...")
    count = await alt_mgr.copy_avatar(avatar_url)
    await msg.edit(content=f"✅ تم نسخ الصورة لـ {count} حساب.")

@main_client.command(name="leave")
async def leave_cmd(ctx):
    await delete_msg(ctx)
    msg = await ctx.send("🔄 جاري إخراج الحسابات من السيرفرات...")
    count = await alt_mgr.leave_all()
    await msg.edit(content=f"✅ الحسابات خرجت من {count} سيرفر.")

@main_client.command(name="addw")
async def addw_cmd(ctx, *, word: str = None):
    await delete_msg(ctx)
    if not word: return await ctx.send("❌ اكتب الكلمة.")
    words_cache.append(word)
    save_words(words_cache)
    await ctx.send(f"✅ تمت الإضافة (المجموع: {len(words_cache)})")

@main_client.command(name="deletw")
async def deletw_cmd(ctx, *, word: str = None):
    await delete_msg(ctx)
    if not word: return await ctx.send("❌ اكتب الكلمة.")
    if word in words_cache:
        words_cache.remove(word)
        save_words(words_cache)
        await ctx.send(f"✅ تم الحذف (الباقي: {len(words_cache)})")
    else:
        await ctx.send("❌ الكلمة مش موجودة.")

@main_client.command(name="words")
async def words_cmd(ctx):
    await delete_msg(ctx)
    if not words_cache: return await ctx.send("📂 فاضي.")
    preview = "\n".join(f"- {w}" for w in words_cache[:15])
    await ctx.send(f"**📂 الكلمات ({len(words_cache)}):**\n{preview}")

if __name__ == "__main__":
    bot_thread = threading.Thread(target=run_main_bot, daemon=True)
    bot_thread.start()
    while True:
        time.sleep(60)