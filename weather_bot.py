import asyncio
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
import aiohttp

# ====== НАСТРОЙКИ ======
import os
BOT_TOKEN = os.getenv("8674305904:AAHY9Jd-ELMUVeWpZMlwAstMJHVwQf_pGSU")          # Получить у @BotFather
WEATHER_API_KEY = os.getenv("4df32cdebc9fdd94236102da9d6d9673")  # Получить на openweathermap.org
# =======================

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


class WeatherStates(StatesGroup):
    waiting_for_city = State()


# --- Клавиатура с быстрыми городами ---
def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🌤 Узнать погоду")],
            [KeyboardButton(text="📍 Моя геолокация", request_location=True)],
        ],
        resize_keyboard=True
    )


# --- Получить погоду по названию города ---
async def get_weather_by_city(city: str) -> str:
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "q": city,
        "appid": WEATHER_API_KEY,
        "units": "metric",
        "lang": "ru"
    }
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as resp:
            if resp.status == 404:
                return None, "Город не найден. Проверь название и попробуй снова."
            if resp.status != 200:
                return None, "Ошибка при запросе к серверу погоды."
            data = await resp.json()
            return data, None


# --- Получить погоду по координатам ---
async def get_weather_by_coords(lat: float, lon: float) -> str:
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "lat": lat,
        "lon": lon,
        "appid": WEATHER_API_KEY,
        "units": "metric",
        "lang": "ru"
    }
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as resp:
            if resp.status != 200:
                return None, "Ошибка при запросе к серверу погоды."
            data = await resp.json()
            return data, None


# --- Форматирование ответа ---
def format_weather(data: dict) -> str:
    city = data["name"]
    country = data["sys"]["country"]
    temp = data["main"]["temp"]
    feels_like = data["main"]["feels_like"]
    description = data["weather"][0]["description"].capitalize()
    humidity = data["main"]["humidity"]
    wind = data["wind"]["speed"]
    pressure = round(data["main"]["pressure"] * 0.750064)  # гПа → мм рт. ст.

    # Иконка по коду погоды
    weather_id = data["weather"][0]["id"]
    if weather_id < 300:
        icon = "⛈"
    elif weather_id < 400:
        icon = "🌧"
    elif weather_id < 600:
        icon = "🌧"
    elif weather_id < 700:
        icon = "❄️"
    elif weather_id < 800:
        icon = "🌫"
    elif weather_id == 800:
        icon = "☀️"
    elif weather_id <= 804:
        icon = "☁️"
    else:
        icon = "🌤"

    return (
        f"{icon} <b>Погода в {city}, {country}</b>\n\n"
        f"🌡 Температура: <b>{temp:+.1f}°C</b>\n"
        f"🤔 Ощущается как: <b>{feels_like:+.1f}°C</b>\n"
        f"📋 Описание: {description}\n"
        f"💧 Влажность: {humidity}%\n"
        f"💨 Ветер: {wind} м/с\n"
        f"🔵 Давление: {pressure} мм рт. ст."
    )


# --- Хендлеры ---

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        f"👋 Привет, <b>{message.from_user.first_name}</b>!\n\n"
        "Я погодный бот. Могу рассказать о погоде в любом городе мира.\n\n"
        "Нажми кнопку ниже или просто напиши название города:",
        parse_mode="HTML",
        reply_markup=main_keyboard()
    )


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    await message.answer(
        "📖 <b>Как пользоваться ботом:</b>\n\n"
        "• Напиши название города — получишь погоду\n"
        "• Нажми «🌤 Узнать погоду» и введи город\n"
        "• Нажми «📍 Моя геолокация» для погоды по геолокации\n\n"
        "<b>Примеры городов:</b> Киев, Львов, Москва, London, Berlin",
        parse_mode="HTML"
    )


@dp.message(F.text == "🌤 Узнать погоду")
async def ask_city(message: types.Message, state: FSMContext):
    await state.set_state(WeatherStates.waiting_for_city)
    await message.answer(
        "🏙 Введи название города:",
        reply_markup=ReplyKeyboardRemove()
    )


@dp.message(F.location)
async def handle_location(message: types.Message):
    lat = message.location.latitude
    lon = message.location.longitude
    data, error = await get_weather_by_coords(lat, lon)
    if error:
        await message.answer(f"❌ {error}", reply_markup=main_keyboard())
    else:
        await message.answer(format_weather(data), parse_mode="HTML", reply_markup=main_keyboard())


@dp.message(WeatherStates.waiting_for_city)
async def handle_city_input(message: types.Message, state: FSMContext):
    await state.clear()
    city = message.text.strip()
    data, error = await get_weather_by_city(city)
    if error:
        await message.answer(f"❌ {error}", reply_markup=main_keyboard())
    else:
        await message.answer(format_weather(data), parse_mode="HTML", reply_markup=main_keyboard())


# Обработка любого текста как названия города
@dp.message(F.text)
async def handle_any_text(message: types.Message):
    city = message.text.strip()
    data, error = await get_weather_by_city(city)
    if error:
        await message.answer(
            f"❌ {error}\n\nПопробуй ввести город на английском или нажми кнопку ниже.",
            reply_markup=main_keyboard()
        )
    else:
        await message.answer(format_weather(data), parse_mode="HTML", reply_markup=main_keyboard())


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
