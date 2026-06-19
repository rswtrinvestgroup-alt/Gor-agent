import os
import asyncio
import datetime
import logging
from typing import Optional

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from openai import OpenAI, APIError, RateLimitError, AuthenticationError, APIConnectionError

from marketing_agent import (
    TELEGRAM_BOT_HANDLE,
    classify_intent,
    configure_client,
    generate_telegram_reply,
    get_landing_welcome,
    get_web_handoff_welcome,
    parse_deep_link_payload,
)

LANDING_QUICK_KEYBOARD = ReplyKeyboardMarkup(
    [
        [KeyboardButton("Lojistik / fulfillment darboğazı")],
        [KeyboardButton("Wildberries / Ozon satıcısıyım")],
        [KeyboardButton("B2B imalat operasyonları")],
    ],
    resize_keyboard=True,
    one_time_keyboard=True,
)

# 1. Loglama ve Güvenlik Ayarları
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

if not OPENAI_API_KEY:
    logger.warning("OPENAI_API_KEY tanımlı değil. AI yanıtları çalışmayacak.")
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
configure_client(client)

# 2. Grup Moderasyonu Fonksiyonu
async def handle_group_moderation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gruptaki spam, küfür veya yetkisiz linkleri temizler."""
    message = update.message
    if not message or not message.text:
        return

    text = message.text.lower()

    spam_indicators = ["http://", "https://", "t.me/", "joinchat", "crypto profit", "casino"]
    profanity_list = ["küfür1", "küfür2", "spam_word"]

    should_delete = any(ind in text for ind in spam_indicators) or any(
        swear in text for swear in profanity_list
    )

    if should_delete:
        try:
            await message.delete()
            logging.info(f"Moderatör: Grup içi ihlal silindi. Kullanıcı ID: {message.from_user.id}")
        except Exception as e:
            logger.error(f"Mesaj silinirken hata oluştu: {e}")


# 3. Arka Planda Akıllı Kurumsal Müşteri Skorlama (Lead Scoring)
def evaluate_lead_score(user_text: str) -> int:
    """Müşteri metnindeki kurumsal sinyallere göre 0-100 arası bir skor üretir."""
    score = 10
    high_value_keywords = {
        "e-commerce": 25, "wildberries": 20, "ozon": 20, "enterprise": 20, "b2b": 15,
        "investment": 20, "bakery": 15, "logistic": 25, "automation": 15, "erp": 20,
        "milyon": 30, "million": 30, "yıllık": 15, "maliyet": 15, "cost": 15, "ceo": 25
    }
    for word, points in high_value_keywords.items():
        if word in user_text.lower():
            score += points
    return min(score, 100)


START_TRIGGERS = {"start", "/start", "başla", "basla", "merhaba", "hello", "hi", "selam"}

AI_SERVICE_UNAVAILABLE_MESSAGE = (
    "Sistemlerimizde şu anda kısa süreli bir güncelleme çalışması yapılmaktadır. "
    "Talebinizi en doğru şekilde işleyebilmemiz için lütfen doğrudan gor077887@gmail.com üzerinden "
    "veya aşağıdaki menü butonlarını kullanarak bizimle Telegram @SargsyanOfLife veya "
    "WhatsApp +7 922 091 8218 veya +34 678 27 66 26 iletişime geçin."
)


def get_welcome_text() -> str:
    return (
        "🎯 *Gor Sargsyan AI Autonomous System Initialized.*\n\n"
        "EN: Welcome! I am Gor's 24/7 AI consultant – powered by Research, Content & Outreach agents. "
        "Describe your business bottleneck or operational challenge for an ROI-focused analysis.\n"
        "ES: ¡Bienvenido! Soy el consultor de IA de Gor. Describa su negocio o desafío operativo.\n"
        "RU: Здравствуйте! Я автономный ИИ-консультант Гора. Опишите операционную проблему.\n"
        "HY: Բարի գալուստ: Ես Գոռի AI օգնականն եմ: Ներկայացրեք ձեր բիզնես մոդելը:\n"
        "TR: Merhaba! Pazar araştırması, içerik ve outreach ajanlarıyla desteklenen otonom danışmanınızım. "
        "Operasyonel darboğazınızı yazın; ROI odaklı analiz sunayım.\n\n"
        "📌 Komutlar: /analiz · /icerik · /iletisim"
    )


def get_chat_history(context: ContextTypes.DEFAULT_TYPE) -> list[dict]:
    return context.user_data.setdefault("chat_history", [])


def append_to_history(context: ContextTypes.DEFAULT_TYPE, role: str, content: str) -> None:
    history = get_chat_history(context)
    history.append({"role": role, "content": content})
    if len(history) > 16:
        context.user_data["chat_history"] = history[-16:]


def apply_landing_attribution(context: ContextTypes.DEFAULT_TYPE, meta: dict) -> None:
    """Landing page'den gelen kullanıcıyı oturum boyunca etiketler."""
    context.user_data["is_from_landing"] = True
    context.user_data["landing_campaign"] = meta["campaign_key"]
    context.user_data["landing_lang"] = meta["lang"]
    context.user_data["traffic_source"] = meta["source"]
    context.user_data["forced_intent"] = meta["intent"]
    context.user_data["landing_arrived_at"] = datetime.datetime.now().isoformat()


def is_landing_user(context: ContextTypes.DEFAULT_TYPE) -> bool:
    return bool(context.user_data.get("is_from_landing"))


async def send_welcome(update: Update, landing_meta: Optional[dict] = None):
    if landing_meta and landing_meta.get("web_session"):
        text = get_web_handoff_welcome(landing_meta["web_session"])
    elif landing_meta:
        text = get_landing_welcome(landing_meta)
    else:
        text = get_welcome_text()
    reply_markup = LANDING_QUICK_KEYBOARD if landing_meta and not landing_meta.get("web_session") else ReplyKeyboardRemove()
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=reply_markup)


async def set_agent_mode(update: Update, context: ContextTypes.DEFAULT_TYPE, intent: str) -> None:
    """Kullanıcıya ajan modunu bildirir ve sonraki yanıtlar için kaydeder."""
    context.user_data["forced_intent"] = intent
    labels = {
        "research": "Pazar Araştırması & Darboğaz Analizi",
        "content": "İçerik & Pazarlama",
        "outreach": "Lead Generation & Outreach",
    }
    await update.message.reply_text(
        f"✅ *{labels[intent]}* modu aktif.\n"
        "Sorunuzu veya işletme bağlamınızı yazın; ROI odaklı danışmanlık yanıtı alacaksınız.",
        parse_mode="Markdown",
    )


async def analiz_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await set_agent_mode(update, context, "research")


async def icerik_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await set_agent_mode(update, context, "content")


async def iletisim_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await set_agent_mode(update, context, "outreach")


# 4. Özel Mesaj (DM) – Pazarlama Ajanları Entegrasyonu
async def handle_private_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Birebir sohbette 3 pazarlama ajanının yetenekleriyle gpt-4o yanıt üretir."""
    user_message = update.message.text.strip()
    user_id = update.message.from_user.id
    user_name = update.message.from_user.first_name

    if user_message.lower() in START_TRIGGERS:
        logger.info(f"Karşılama mesajı gönderildi. Kullanıcı: {user_name} (ID: {user_id})")
        context.user_data.pop("forced_intent", None)
        context.user_data.pop("traffic_source", None)
        context.user_data.pop("is_from_landing", None)
        context.user_data.pop("landing_campaign", None)
        await send_welcome(update)
        return

    if not client:
        logger.error("OpenAI istemcisi yapılandırılmamış.")
        await update.message.reply_text(
            "AI asistan şu anda yapılandırılmamış. Lütfen doğrudan gor077887@gmail.com üzerinden iletişime geçin."
        )
        return

    current_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lead_score = evaluate_lead_score(user_message)
    forced_intent = context.user_data.get("forced_intent")
    if forced_intent and not is_landing_user(context):
        forced_intent = context.user_data.pop("forced_intent", None)
    traffic_source = context.user_data.get("traffic_source", "")
    intent = classify_intent(user_message, explicit_intent=forced_intent)
    chat_history = get_chat_history(context)

    if is_landing_user(context):
        logger.info(
            f"📥 LANDING LEAD mesajı | kullanıcı={user_name} (ID={user_id}) | "
            f"kampanya={context.user_data.get('landing_campaign')} | "
            f"kaynak={traffic_source} | skor={lead_score}"
        )

    if lead_score >= 60:
        logger.info(
            f"🚨 KRİTİK B2B LEAD YAKALANDI! Kullanıcı: {user_name} (ID: {user_id}), "
            f"Skor: {lead_score}, Intent: {intent}"
        )

    await update.message.chat.send_action("typing")

    try:
        logger.info(
            f"OpenAI isteği başlatıldı. Kullanıcı: {user_name} (ID: {user_id}), Intent: {intent}"
        )
        ai_reply = await asyncio.to_thread(
            generate_telegram_reply,
            user_message=user_message,
            user_name=user_name,
            lead_score=lead_score,
            current_time=current_time_str,
            chat_history=chat_history,
            intent=intent,
            source=traffic_source,
        )

        append_to_history(context, "user", user_message)
        append_to_history(context, "assistant", ai_reply)

        reply_markup = ReplyKeyboardRemove() if is_landing_user(context) else None

        if len(ai_reply) > 4000:
            for i, chunk in enumerate(_split_message(ai_reply, 4000)):
                await update.message.reply_text(
                    chunk,
                    reply_markup=reply_markup if i == 0 else None,
                )
        else:
            await update.message.reply_text(ai_reply, reply_markup=reply_markup)

        logger.info(f"OpenAI yanıtı gönderildi. Kullanıcı: {user_name} (ID: {user_id})")

    except RateLimitError as e:
        logger.error(f"OpenAI hız/kota hatası: {e}")
        await update.message.reply_text(AI_SERVICE_UNAVAILABLE_MESSAGE)
    except AuthenticationError as e:
        logger.error(f"OpenAI kimlik doğrulama hatası: {e}")
        await update.message.reply_text(AI_SERVICE_UNAVAILABLE_MESSAGE)
    except APIConnectionError as e:
        logger.error(f"OpenAI bağlantı hatası: {e}")
        await update.message.reply_text(AI_SERVICE_UNAVAILABLE_MESSAGE)
    except APIError as e:
        logger.error(f"OpenAI API hatası: {e}")
        await update.message.reply_text(AI_SERVICE_UNAVAILABLE_MESSAGE)
    except Exception as e:
        logger.exception(f"Beklenmeyen hata (kullanıcı: {user_name}, ID: {user_id}): {e}")
        await update.message.reply_text(AI_SERVICE_UNAVAILABLE_MESSAGE)


def _split_message(text: str, max_len: int) -> list[str]:
    """Uzun Telegram yanıtlarını parçalara böler."""
    if len(text) <= max_len:
        return [text]
    chunks = []
    while text:
        if len(text) <= max_len:
            chunks.append(text)
            break
        split_at = text.rfind("\n", 0, max_len)
        if split_at == -1:
            split_at = max_len
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip()
    return chunks


# 5. Başlangıç Komutu (/start) – Landing deep link desteği
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kullanıcı bota ilk tıkladığında veya landing deep link ile geldiğinde tetiklenir."""
    if update.message.chat.type != "private":
        return

    user_name = update.message.from_user.first_name
    payload = " ".join(context.args).strip() if context.args else ""

    if payload:
        meta = parse_deep_link_payload(payload)
        apply_landing_attribution(context, meta)
        logger.info(
            f"🌐 LANDING PAGE ZİYARETÇİSİ | kampanya={meta['campaign_key']} | "
            f"dil={meta['lang']} | kaynak={meta['source']} | kullanıcı={user_name} "
            f"(ID={update.message.from_user.id})"
        )
        await send_welcome(update, landing_meta=meta)
        return

    context.user_data.pop("forced_intent", None)
    context.user_data.pop("traffic_source", None)
    context.user_data.pop("is_from_landing", None)
    context.user_data.pop("landing_campaign", None)
    logger.info(f"/start komutu alındı. Kullanıcı: {user_name}")
    await send_welcome(update)


# 6. Ana Uygulama Çalıştırıcı Döngü
def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("analiz", analiz_command))
    app.add_handler(CommandHandler("research", analiz_command))
    app.add_handler(CommandHandler("icerik", icerik_command))
    app.add_handler(CommandHandler("content", icerik_command))
    app.add_handler(CommandHandler("iletisim", iletisim_command))
    app.add_handler(CommandHandler("outreach", iletisim_command))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.TEXT, handle_group_moderation))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT, handle_private_chat))
    app.add_handler(MessageHandler(filters.ChatType.CHANNEL & filters.TEXT, handle_group_moderation))

    print(f"Gor Çift Çekirdekli AI Bot Başlatılıyor... (Marketing Agents → {TELEGRAM_BOT_HANDLE})")
    asyncio.set_event_loop(asyncio.new_event_loop())
    app.run_polling()


if __name__ == "__main__":
    main()
