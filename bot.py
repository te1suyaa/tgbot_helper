"""
Telegram Assistant Bot
Полнофункциональный бот с API интеграцией, FSM, играми и памятью пользователей.
"""

import asyncio
import logging
import random
import json
import os
import re
import math
from datetime import datetime
from pathlib import Path

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message, CallbackQuery,
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardRemove
)

import requests
from config import BOT_TOKEN, WEATHER_API_KEY, EXCHANGE_API_KEY
from logger import setup_logger, log_action
from user_memory import UserMemory

# ─── Логирование ───────────────────────────────────────────────────────────────
logger = setup_logger()

# ─── Хранилище пользователей ───────────────────────────────────────────────────
memory = UserMemory()

# ─── FSM состояния ─────────────────────────────────────────────────────────────
class CalcState(StatesGroup):
    waiting_for_expression = State()

class NumberAnalyzeState(StatesGroup):
    waiting_for_number = State()

class GuessGameState(StatesGroup):
    playing = State()

class QuizState(StatesGroup):
    answering = State()

class RegistrationState(StatesGroup):
    waiting_for_name = State()

# ─── Роутер ────────────────────────────────────────────────────────────────────
router = Router()

# ═══════════════════════════════════════════════════════════════════════════════
# ЧАСТЬ 1: Базовые команды
# ═══════════════════════════════════════════════════════════════════════════════

def main_menu_keyboard():
    """Главное меню с кнопками."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🌤 Погода"), KeyboardButton(text="💱 Курс валют")],
            [KeyboardButton(text="🎲 Случайное число"), KeyboardButton(text="💡 Факт дня")],
            [KeyboardButton(text="🧮 Калькулятор"), KeyboardButton(text="🎮 Угадай число")],
            [KeyboardButton(text="📊 Анализ числа"), KeyboardButton(text="❓ Викторина")],
            [KeyboardButton(text="👤 Мой профиль"), KeyboardButton(text="❓ Помощь")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие или введите команду..."
    )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    name = memory.get_name(user_id) or message.from_user.first_name

    log_action(user_id, "/start")

    if memory.get_name(user_id):
        text = (
            f"👋 С возвращением, <b>{name}</b>!\n\n"
            "Я твой умный помощник. Чем могу помочь?"
        )
    else:
        text = (
            f"👋 Привет, <b>{message.from_user.first_name}</b>!\n\n"
            "Я — <b>AssistBot</b> 🤖, твой персональный помощник.\n\n"
            "Я умею:\n"
            "• 🌤 Показывать погоду\n"
            "• 💱 Сообщать курсы валют\n"
            "• 🧮 Считать выражения\n"
            "• 🎮 Играть в игры\n"
            "• 💡 Рассказывать интересные факты\n"
            "• 🔢 Анализировать числа\n\n"
            "Используй кнопки меню или команды. Введи /help для справки.\n\n"
            "Хочешь, я запомню твоё имя? Используй /setname"
        )

    await message.answer(text, reply_markup=main_menu_keyboard(), parse_mode="HTML")


@router.message(Command("help"))
@router.message(F.text == "❓ Помощь")
async def cmd_help(message: Message):
    log_action(message.from_user.id, "/help")
    text = (
        "📋 <b>Список команд:</b>\n\n"
        "<b>Основные:</b>\n"
        "/start — запустить бота\n"
        "/help — это меню\n"
        "/about — о боте\n"
        "/setname — сохранить имя\n\n"
        "<b>Утилиты:</b>\n"
        "/calc — калькулятор (напр: 2 + 2)\n"
        "/random — случайное число\n"
        "/analyze — анализ числа\n\n"
        "<b>API данные:</b>\n"
        "/weather &lt;город&gt; — погода\n"
        "/rate — курс валют\n"
        "/fact — случайный факт\n\n"
        "<b>Игры:</b>\n"
        "/guess — угадай число\n"
        "/quiz — викторина\n\n"
        "<b>Профиль:</b>\n"
        "/profile — мой профиль\n"
        "/stats — моя статистика\n"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(Command("about"))
async def cmd_about(message: Message):
    log_action(message.from_user.id, "/about")
    text = (
        "🤖 <b>AssistBot v1.0</b>\n\n"
        "Многофункциональный Telegram-помощник:\n\n"
        "• <b>Погода</b> — OpenWeatherMap API\n"
        "• <b>Курс валют</b> — ExchangeRate API\n"
        "• <b>Факты</b> — uselessfacts.jsph.pl\n"
        "• <b>Игры</b> — встроенные мини-игры\n"
        "• <b>Память</b> — сохраняет твои данные\n"
        "• <b>Логи</b> — записывает действия\n\n"
        "Разработан на Python + aiogram 3\n"
        f"Дата сборки: {datetime.now().strftime('%d.%m.%Y')}"
    )
    await message.answer(text, parse_mode="HTML")


# ═══════════════════════════════════════════════════════════════════════════════
# ЧАСТЬ 2: Логика и FSM
# ═══════════════════════════════════════════════════════════════════════════════

# ─── Анализ числа ──────────────────────────────────────────────────────────────

@router.message(Command("analyze"))
@router.message(F.text == "📊 Анализ числа")
async def cmd_analyze(message: Message, state: FSMContext):
    log_action(message.from_user.id, "analyze")
    await state.set_state(NumberAnalyzeState.waiting_for_number)
    await message.answer(
        "🔢 Введите любое число для анализа:",
        reply_markup=ReplyKeyboardRemove()
    )


@router.message(NumberAnalyzeState.waiting_for_number)
async def process_number(message: Message, state: FSMContext):
    await state.clear()
    try:
        num = float(message.text.strip().replace(",", "."))
        results = []

        # Чётное/нечётное
        if num == int(num):
            n = int(num)
            results.append(f"{'Чётное' if n % 2 == 0 else 'Нечётное'} число")
            if n > 1:
                is_prime = all(n % i != 0 for i in range(2, int(n**0.5)+1))
                results.append(f"{'Простое' if is_prime else 'Составное'} число")

        # Положительное/отрицательное
        if num > 0:
            results.append("Положительное ✅")
        elif num < 0:
            results.append("Отрицательное ❌")
        else:
            results.append("Ноль 🟡")

        # Квадратный корень (для положительных)
        if num >= 0:
            results.append(f"√{num:.0f} ≈ {math.sqrt(num):.4f}")

        # Квадрат
        results.append(f"{num}² = {num**2:.2f}")

        text = f"🔢 <b>Анализ числа {num}:</b>\n\n" + "\n".join(f"• {r}" for r in results)
        memory.increment_stat(message.from_user.id, "numbers_analyzed")
        await message.answer(text, reply_markup=main_menu_keyboard(), parse_mode="HTML")

    except ValueError:
        await message.answer(
            "❌ Это не число. Попробуйте ещё раз или нажмите /start",
            reply_markup=main_menu_keyboard()
        )


# ─── Калькулятор ───────────────────────────────────────────────────────────────

@router.message(Command("calc"))
@router.message(F.text == "🧮 Калькулятор")
async def cmd_calc(message: Message, state: FSMContext):
    log_action(message.from_user.id, "calc")
    await state.set_state(CalcState.waiting_for_expression)
    await message.answer(
        "🧮 Введите математическое выражение:\n\n"
        "Примеры: <code>2 + 2</code>, <code>10 * 5</code>, <code>sqrt(16)</code>, <code>2**10</code>",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardRemove()
    )


@router.message(CalcState.waiting_for_expression)
async def process_calc(message: Message, state: FSMContext):
    await state.clear()
    expr = message.text.strip()

    # Безопасное вычисление
    safe_expr = expr.replace("sqrt", "math.sqrt").replace("^", "**")
    allowed = set("0123456789+-*/().% mathsqr")
    if not all(c in allowed for c in safe_expr.replace("math.sqrt", "").replace(" ", "")):
        await message.answer("❌ Недопустимые символы в выражении.", reply_markup=main_menu_keyboard())
        return

    try:
        result = eval(safe_expr, {"__builtins__": {}, "math": math})
        memory.increment_stat(message.from_user.id, "calculations")
        await message.answer(
            f"🧮 <code>{expr}</code> = <b>{result}</b>",
            reply_markup=main_menu_keyboard(),
            parse_mode="HTML"
        )
    except Exception:
        await message.answer("❌ Ошибка вычисления. Проверьте выражение.", reply_markup=main_menu_keyboard())


# ─── Случайное число ───────────────────────────────────────────────────────────

@router.message(Command("random"))
@router.message(F.text == "🎲 Случайное число")
async def cmd_random(message: Message):
    log_action(message.from_user.id, "random")
    num = random.randint(1, 100)
    funny = "🎯 Почти середина!" if 45 <= num <= 55 else ("🔥 Большое!" if num > 75 else "🌱 Маленькое!")
    await message.answer(
        f"🎲 Случайное число от 1 до 100:\n\n<b>{num}</b>\n\n{funny}",
        parse_mode="HTML"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# ЧАСТЬ 3: Внешние API
# ═══════════════════════════════════════════════════════════════════════════════

# ─── Погода ────────────────────────────────────────────────────────────────────

WEATHER_EMOJIS = {
    "Clear": "☀️", "Clouds": "☁️", "Rain": "🌧", "Drizzle": "🌦",
    "Thunderstorm": "⛈", "Snow": "❄️", "Mist": "🌫", "Fog": "🌫",
    "Haze": "🌫", "Smoke": "💨", "Dust": "💨", "Sand": "💨",
    "Tornado": "🌪", "Squall": "💨"
}


@router.message(Command("weather"))
@router.message(F.text == "🌤 Погода")
async def cmd_weather(message: Message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or message.text == "🌤 Погода":
        # Inline кнопки быстрых городов
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="🏙 Астана", callback_data="weather_Astana"),
                InlineKeyboardButton(text="🌆 Алматы", callback_data="weather_Almaty"),
            ],
            [
                InlineKeyboardButton(text="🌍 Москва", callback_data="weather_Moscow"),
                InlineKeyboardButton(text="🗼 Стамбул", callback_data="weather_Istanbul"),
            ],
        ])
        await message.answer(
            "🌤 <b>Погода</b>\n\nВведите: <code>/weather Астана</code>\nили выберите город:",
            reply_markup=kb,
            parse_mode="HTML"
        )
        return

    city = parts[1].strip()
    await fetch_and_send_weather(message, city)


@router.callback_query(F.data.startswith("weather_"))
async def weather_callback(callback: CallbackQuery):
    city = callback.data.split("_", 1)[1]
    await callback.answer()
    await fetch_and_send_weather(callback.message, city)


async def fetch_and_send_weather(message: Message, city: str):
    log_action(message.chat.id, f"weather:{city}")
    try:
        url = "https://api.openweathermap.org/data/2.5/weather"
        params = {
            "q": city,
            "appid": WEATHER_API_KEY,
            "units": "metric",
            "lang": "ru"
        }
        r = requests.get(url, params=params, timeout=5)
        data = r.json()

        if data.get("cod") != 200:
            await message.answer(f"❌ Город «{city}» не найден.")
            return

        w = data["weather"][0]
        main = data["main"]
        wind = data["wind"]
        emoji = WEATHER_EMOJIS.get(w["main"], "🌡")

        feels = main["feels_like"]
        feel_text = "🥶 Очень холодно" if feels < -10 else ("❄️ Холодно" if feels < 0 else ("🌡 Прохладно" if feels < 15 else ("😊 Комфортно" if feels < 25 else "🔥 Жарко")))

        text = (
            f"{emoji} <b>Погода в {data['name']}, {data['sys']['country']}</b>\n\n"
            f"🌡 Температура: <b>{main['temp']:.1f}°C</b>\n"
            f"🤔 Ощущается: {main['feels_like']:.1f}°C — {feel_text}\n"
            f"💧 Влажность: {main['humidity']}%\n"
            f"🌬 Ветер: {wind['speed']} м/с\n"
            f"☁️ Описание: {w['description'].capitalize()}\n"
            f"👁 Видимость: {data.get('visibility', 0)//1000} км"
        )
        await message.answer(text, parse_mode="HTML", reply_markup=main_menu_keyboard())

    except requests.Timeout:
        await message.answer("⏰ Сервер погоды не отвечает. Попробуйте позже.")
    except Exception as e:
        logger.error(f"Weather error: {e}")
        await message.answer("❌ Ошибка при получении погоды.")


# ─── Курс валют ────────────────────────────────────────────────────────────────

@router.message(Command("rate"))
@router.message(F.text == "💱 Курс валют")
async def cmd_rate(message: Message):
    log_action(message.from_user.id, "rate")
    try:
        url = f"https://v6.exchangerate-api.com/v6/{EXCHANGE_API_KEY}/latest/USD"
        r = requests.get(url, timeout=5)
        data = r.json()

        if data.get("result") != "success":
            raise ValueError("API error")

        rates = data["conversion_rates"]
        update_time = datetime.now().strftime("%d.%m.%Y %H:%M")

        text = (
            f"💱 <b>Курсы валют</b> (база: USD)\n"
            f"🕐 Обновлено: {update_time}\n\n"
            f"🇷🇺 1 USD = <b>{rates.get('RUB', '?'):.2f} RUB</b>\n"
            f"🇰🇿 1 USD = <b>{rates.get('KZT', '?'):.2f} KZT</b>\n"
            f"🇪🇺 1 USD = <b>{rates.get('EUR', '?'):.4f} EUR</b>\n"
            f"🇬🇧 1 USD = <b>{rates.get('GBP', '?'):.4f} GBP</b>\n"
            f"🇨🇳 1 USD = <b>{rates.get('CNY', '?'):.4f} CNY</b>\n"
            f"🇹🇷 1 USD = <b>{rates.get('TRY', '?'):.2f} TRY</b>\n"
        )
        await message.answer(text, parse_mode="HTML", reply_markup=main_menu_keyboard())

    except requests.Timeout:
        await message.answer("⏰ Сервис валют не отвечает.")
    except Exception as e:
        logger.error(f"Rate error: {e}")
        await message.answer("❌ Ошибка при получении курсов валют.")


# ─── Случайный факт ────────────────────────────────────────────────────────────

@router.message(Command("fact"))
@router.message(F.text == "💡 Факт дня")
async def cmd_fact(message: Message):
    log_action(message.from_user.id, "fact")
    try:
        r = requests.get(
            "https://uselessfacts.jsph.pl/api/v2/facts/random?language=en",
            timeout=5
        )
        data = r.json()
        fact = data.get("text", "Факт не найден.")
        memory.increment_stat(message.from_user.id, "facts_read")

        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔄 Ещё факт", callback_data="next_fact")
        ]])
        await message.answer(
            f"💡 <b>Случайный факт:</b>\n\n{fact}",
            parse_mode="HTML",
            reply_markup=kb
        )
    except Exception as e:
        logger.error(f"Fact error: {e}")
        await message.answer("❌ Не удалось получить факт. Попробуйте позже.")


@router.callback_query(F.data == "next_fact")
async def next_fact_callback(callback: CallbackQuery):
    await callback.answer()
    await cmd_fact(callback.message)


# ═══════════════════════════════════════════════════════════════════════════════
# РАСШИРЕНИЕ 1: Умный помощник (распознавание намерений)
# ═══════════════════════════════════════════════════════════════════════════════

INTENT_PATTERNS = {
    "weather": [
        r"погод[ауе]?\s+в\s+(\w+)",
        r"(холодно|тепло|жарко)\s+(?:ли\s+)?в\s+(\w+)",
        r"как\s+(?:там\s+)?(?:погода\s+)?в\s+(\w+)",
        r"(\w+)\s+погода",
    ],
    "rate_usd": [
        r"курс\s+доллар",
        r"доллар\s+(?:сегодня|сейчас|к\s+рублю|к\s+тенге)",
        r"сколько\s+стоит\s+доллар",
    ],
    "rate_eur": [
        r"курс\s+евро",
        r"евро\s+(?:сегодня|сейчас)",
    ],
    "fact": [
        r"расскажи\s+(?:что-нибудь|интересное|факт)",
        r"интересн(?:ый|ый\s+факт)",
    ],
    "hello": [
        r"^привет$", r"^хай$", r"^здравствуй", r"^салам", r"^hello", r"^hi$"
    ]
}


async def detect_intent(message: Message, state: FSMContext):
    """Распознавание намерений из свободного текста."""
    text = message.text.lower().strip()

    for pattern in INTENT_PATTERNS["hello"]:
        if re.search(pattern, text):
            name = memory.get_name(message.from_user.id) or message.from_user.first_name
            await message.answer(
                f"👋 Привет, {name}! Чем могу помочь?\n"
                "Используй кнопки меню или введи /help"
            )
            return True

    for pattern in INTENT_PATTERNS["weather"]:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            city = m.group(2) if len(m.groups()) >= 2 else m.group(1)
            await fetch_and_send_weather(message, city)
            return True

    for pattern in INTENT_PATTERNS["rate_usd"] + INTENT_PATTERNS["rate_eur"]:
        if re.search(pattern, text):
            await cmd_rate(message)
            return True

    for pattern in INTENT_PATTERNS["fact"]:
        if re.search(pattern, text):
            await cmd_fact(message)
            return True

    return False


# ═══════════════════════════════════════════════════════════════════════════════
# РАСШИРЕНИЕ 2: Мини-игра «Угадай число»
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(Command("guess"))
@router.message(F.text == "🎮 Угадай число")
async def cmd_guess(message: Message, state: FSMContext):
    log_action(message.from_user.id, "guess_game")
    secret = random.randint(1, 100)
    await state.set_state(GuessGameState.playing)
    await state.update_data(secret=secret, attempts=0, max_attempts=7)
    await message.answer(
        "🎮 <b>Игра: Угадай число!</b>\n\n"
        "Я загадал число от <b>1 до 100</b>.\n"
        "У тебя <b>7 попыток</b>. Удачи! 🍀\n\n"
        "Введи своё число:",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardRemove()
    )


@router.message(GuessGameState.playing)
async def process_guess(message: Message, state: FSMContext):
    data = await state.get_data()
    secret = data["secret"]
    attempts = data["attempts"] + 1
    max_attempts = data["max_attempts"]

    try:
        guess = int(message.text.strip())
    except ValueError:
        await message.answer("🔢 Введите целое число от 1 до 100.")
        return

    if guess < 1 or guess > 100:
        await message.answer("❌ Число должно быть от 1 до 100.")
        return

    await state.update_data(attempts=attempts)
    remaining = max_attempts - attempts

    if guess == secret:
        memory.increment_stat(message.from_user.id, "games_won")
        await state.clear()
        await message.answer(
            f"🎉 <b>Верно!</b> Число было <b>{secret}</b>!\n"
            f"Ты угадал за <b>{attempts}</b> попытк{'у' if attempts==1 else 'и' if attempts<5 else ''}!\n\n"
            f"{'🏆 Великолепно!' if attempts <= 3 else '⭐ Отлично!' if attempts <= 5 else '👍 Молодец!'}",
            reply_markup=main_menu_keyboard(),
            parse_mode="HTML"
        )
    elif remaining == 0:
        await state.clear()
        await message.answer(
            f"😢 Попытки закончились! Загаданное число было <b>{secret}</b>.\n"
            "Попробуй ещё раз — /guess",
            reply_markup=main_menu_keyboard(),
            parse_mode="HTML"
        )
    else:
        hint = "📈 Больше!" if guess < secret else "📉 Меньше!"
        bar = "❤️" * remaining + "🖤" * (max_attempts - remaining)
        await message.answer(
            f"{hint}\n\n"
            f"Попытка {attempts}/{max_attempts}\n"
            f"Жизни: {bar}\n\n"
            f"Осталось попыток: {remaining}"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# РАСШИРЕНИЕ 3: Память пользователя
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(Command("setname"))
async def cmd_setname(message: Message, state: FSMContext):
    await state.set_state(RegistrationState.waiting_for_name)
    await message.answer(
        "✏️ Введите ваше имя, и я буду его помнить:",
        reply_markup=ReplyKeyboardRemove()
    )


@router.message(RegistrationState.waiting_for_name)
async def process_name(message: Message, state: FSMContext):
    await state.clear()
    name = message.text.strip()[:50]
    memory.set_name(message.from_user.id, name)
    log_action(message.from_user.id, f"set_name:{name}")
    await message.answer(
        f"✅ Отлично, <b>{name}</b>! Я запомнил твоё имя.",
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML"
    )


@router.message(Command("profile"))
@router.message(F.text == "👤 Мой профиль")
async def cmd_profile(message: Message):
    uid = message.from_user.id
    name = memory.get_name(uid) or message.from_user.first_name
    stats = memory.get_stats(uid)

    text = (
        f"👤 <b>Профиль: {name}</b>\n\n"
        f"📊 Статистика использования:\n"
        f"🧮 Вычислений: {stats.get('calculations', 0)}\n"
        f"🔢 Чисел проанализировано: {stats.get('numbers_analyzed', 0)}\n"
        f"💡 Фактов прочитано: {stats.get('facts_read', 0)}\n"
        f"🏆 Игр выиграно: {stats.get('games_won', 0)}\n"
    )
    await message.answer(text, parse_mode="HTML")


# ═══════════════════════════════════════════════════════════════════════════════
# РАСШИРЕНИЕ 4: Викторина
# ═══════════════════════════════════════════════════════════════════════════════

QUIZ_QUESTIONS = [
    {"q": "🌍 Столица Казахстана?", "options": ["Алматы", "Астана", "Шымкент", "Атырау"], "answer": 1},
    {"q": "🔢 Сколько будет 7 × 8?", "options": ["54", "56", "58", "64"], "answer": 1},
    {"q": "🐋 Самое большое животное на Земле?", "options": ["Слон", "Акула-кит", "Синий кит", "Гигантский кальмар"], "answer": 2},
    {"q": "🌡 При какой температуре кипит вода?", "options": ["90°C", "95°C", "100°C", "110°C"], "answer": 2},
    {"q": "⚡ Кто изобрёл лампочку?", "options": ["Тесла", "Эдисон", "Фарадей", "Вольт"], "answer": 1},
    {"q": "🪐 Какая планета ближайшая к Солнцу?", "options": ["Венера", "Земля", "Меркурий", "Марс"], "answer": 2},
    {"q": "📏 Сколько сантиметров в метре?", "options": ["10", "100", "1000", "50"], "answer": 1},
]


@router.message(Command("quiz"))
@router.message(F.text == "❓ Викторина")
async def cmd_quiz(message: Message, state: FSMContext):
    log_action(message.from_user.id, "quiz")
    question = random.choice(QUIZ_QUESTIONS)
    await state.set_state(QuizState.answering)
    await state.update_data(answer=question["answer"], question=question["q"])

    buttons = [
        [InlineKeyboardButton(text=f"{['A', 'B', 'C', 'D'][i]}. {opt}", callback_data=f"quiz_{i}")]
        for i, opt in enumerate(question["options"])
    ]
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)

    await message.answer(
        f"❓ <b>Викторина</b>\n\n{question['q']}",
        reply_markup=kb,
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("quiz_"), QuizState.answering)
async def process_quiz(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    chosen = int(callback.data.split("_")[1])
    correct = data["answer"]

    if chosen == correct:
        memory.increment_stat(callback.from_user.id, "games_won")
        await callback.message.edit_text(
            f"✅ <b>Правильно!</b>\n\n{data['question']}\n\n🏆 Молодец!",
            parse_mode="HTML"
        )
    else:
        await callback.message.edit_text(
            f"❌ <b>Неверно!</b>\n\n{data['question']}\n\n"
            f"Правильный ответ: <b>{['A', 'B', 'C', 'D'][correct]}</b>",
            parse_mode="HTML"
        )
    await callback.answer()
    await callback.message.answer("Ещё викторину? /quiz", reply_markup=main_menu_keyboard())


# ═══════════════════════════════════════════════════════════════════════════════
# Обработчик неизвестных сообщений
# ═══════════════════════════════════════════════════════════════════════════════

@router.message()
async def handle_unknown(message: Message, state: FSMContext):
    """Обработка всех прочих сообщений с определением намерений."""
    if message.text:
        recognized = await detect_intent(message, state)
        if not recognized:
            await message.answer(
                "🤔 Я не понял команду.\n\n"
                "Используй кнопки меню или введи /help для списка команд.\n\n"
                "💡 <i>Совет: можно писать мне естественным языком, например:\n"
                "«погода в Алматы» или «курс доллара»</i>",
                parse_mode="HTML"
            )


# ═══════════════════════════════════════════════════════════════════════════════
# Запуск бота
# ═══════════════════════════════════════════════════════════════════════════════

async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    logger.info("🚀 Бот запущен!")
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
