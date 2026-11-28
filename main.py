import asyncio

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import  Dispatcher

from data.config import REFRESH_INTERVAL_ALERT, PARSER_REFRESH_INTERVAL_IN_MINUTES
from bot_instance import bot

from handlers.user_private import user_private_router
from event_scheduler import parser_scheduler, notify_scheduler

dp = Dispatcher()
scheduler = AsyncIOScheduler()

dp.include_router(user_private_router)

async def main():

    await parser_scheduler() #init call
    await notify_scheduler() #init call

    scheduler.add_job(parser_scheduler, 'interval', minutes=PARSER_REFRESH_INTERVAL_IN_MINUTES)
    scheduler.add_job(notify_scheduler, 'interval', minutes=REFRESH_INTERVAL_ALERT)

    scheduler.start()
    await dp.start_polling(bot)


asyncio.run(main())

