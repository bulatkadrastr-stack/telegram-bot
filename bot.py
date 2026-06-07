import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
import aiohttp

# ===== НАСТРОЙКИ (ЗАМЕНИТЕ ЭТИ ДВЕ СТРОЧКИ) =====
import os

TOKEN = os.environ.get("TELEGRAM_TOKEN")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
# ================================================

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Отключаем лишние логи
logging.getLogger("aiogram").setLevel(logging.WARNING)
logging.basicConfig(level=logging.WARNING)

bot = Bot(token=TOKEN)
dp = Dispatcher()

# История диалогов для каждого пользователя
user_history = {}

def get_history(user_id):
    if user_id not in user_history:
        user_history[user_id] = []
    return user_history[user_id]

async def ask_ai(prompt, history):
    """Отправляет запрос к бесплатной нейросети через OpenRouter"""
    
    messages = history + [{"role": "user", "content": prompt}]
    
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://t.me/yourbot",
        "X-Title": "Telegram Bot"
    }
    
    # ИСПРАВЛЕНО: используем рабочие бесплатные модели
    data = {
        "model": "openrouter/free",  # автоматический выбор лучшей бесплатной модели
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 1000
    }
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(OPENROUTER_API_URL, json=data, headers=headers, timeout=60) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    return result["choices"][0]["message"]["content"]
                elif resp.status == 404:
                    # Попробуем конкретную бесплатную модель
                    return await try_fallback_model(prompt, history)
                else:
                    return f"❌ Ошибка API: {resp.status}"
        except asyncio.TimeoutError:
            return "⏰ Нейросеть не ответила вовремя. Попробуйте ещё раз."
        except Exception as e:
            return f"⚠️ Ошибка: {str(e)}"

async def try_fallback_model(prompt, history):
    """Пробует конкретную бесплатную модель, если openrouter/free не сработал"""
    
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    
    # Список проверенных бесплатных моделей на OpenRouter [citation:4][citation:8]
    free_models = [
        "google/gemma-2-9b-it:free",
        "microsoft/phi-3-medium-128k-instruct:free", 
        "meta-llama/llama-3.2-3b-instruct:free",
        "qwen/qwen-2.5-7b-instruct:free"
    ]
    
    for model in free_models:
        data = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
            "max_tokens": 500
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(OPENROUTER_API_URL, json=data, headers=headers, timeout=30) as resp:
                    if resp.status == 200:
                        result = await resp.json()
                        return result["choices"][0]["message"]["content"]
        except:
            continue
    
    return "😔 Не удалось получить ответ от нейросети. Попробуйте позже."

@dp.message(Command("start"))
async def start_command(message: types.Message):
    await message.answer(
        "🤖 Привет! Я бот с бесплатной нейросетью.\n\n"
        "Просто напиши мне что угодно — я отвечу.\n\n"
        "📋 Команды:\n"
        "/clear — очистить историю диалога\n"
        "/info — информация о вас\n\n"
        "⚡ Работаю через OpenRouter с бесплатными моделями."
    )

@dp.message(Command("help"))
async def help_command(message: types.Message):
    await message.answer(
        "📋 Команды:\n"
        "/start — начать общение\n"
        "/help — эта справка\n"
        "/info — информация о вас\n"
        "/clear — очистить историю\n\n"
        "Просто пиши сообщения — нейросеть ответит!"
    )

@dp.message(Command("info"))
async def info_command(message: types.Message):
    user = message.from_user
    text = f"👤 Имя: {user.first_name}\n🆔 ID: {user.id}"
    if user.username:
        text += f"\n🔗 Username: @{user.username}"
    await message.answer(text)

@dp.message(Command("clear"))
async def clear_history(message: types.Message):
    user_id = message.from_user.id
    if user_id in user_history:
        user_history[user_id] = []
    await message.answer("🧹 История диалога очищена!")

@dp.message()
async def chat_with_ai(message: types.Message):
    user_id = message.from_user.id
    user_text = message.text
    
    # Показываем, что бот печатает
    await bot.send_chat_action(user_id, action="typing")
    
    # Получаем историю пользователя
    history = get_history(user_id)
    
    # Отправляем запрос к нейросети
    answer = await ask_ai(user_text, history)
    
    # Сохраняем диалог в историю
    history.append({"role": "user", "content": user_text})
    history.append({"role": "assistant", "content": answer})
    
    # Ограничиваем историю 10 сообщениями
    if len(history) > 10:
        user_history[user_id] = history[-10:]
    
    await message.answer(answer)

async def main():
    print("🤖 Бот с бесплатной нейросетью запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())