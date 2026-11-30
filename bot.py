import os,asyncio
from aiogram import Bot,Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message,ReplyKeyboardMarkup,KeyboardButton,WebAppInfo
TOKEN=os.environ["BOT_TOKEN"]; WEBAPP=os.environ["WEBAPP_URL"]
bot=Bot(TOKEN); dp=Dispatcher()
@dp.message(CommandStart())
async def start(m:Message):
 await m.answer("Открой Mini App, чтобы смотреть объявления и управлять своими товарами.",reply_markup=ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="Открыть Mini App",web_app=WebAppInfo(url=WEBAPP))]],resize_keyboard=True))
async def main(): await dp.start_polling(bot)
if __name__=="__main__":asyncio.run(main())
