import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot, Dispatcher
from datetime import datetime

from data.config import TOKEN, RATE_LIMIT, REFRESH_INTERVAL_ALERT, KYIV_TZ, PARSER_REFRESH_INTERVAL_IN_MINUTES
from bot_instance import bot
#from auto_update import updates
#from storage import load, save, get_all_users
#from logic import get_from_api, get_yasno_data
#rom database import session_factory, User
#from sqlalchemy import select, update
from handlers.user_private import user_private_router
from event_scheduler import parser_scheduler, notify_scheduler

#from alert import alert_groups_list



dp = Dispatcher()
scheduler = AsyncIOScheduler()

dp.include_router(user_private_router)

async def noti(provider, lst, cur):
    async with session_factory() as session:
        #print("Starting notify!")
        if lst == cur:
            #print(f"Last status == current status {provider}!")
            return

        if cur.get("1.1", {}).get("today", {}).get("status" , "") == "EmergencyShutdowns":
            # Получаем пользователей, которым нужно сменить статус
            await session.execute(
                update(User)
                .where(User.last_status == "Normal")
                .values(last_status="EmergencyShutdowns")
            )
            await session.commit()

            result = await session.execute(
                select(User.id, User.groups).where(User.last_status == "EmergencyShutdowns")
            )
            users_to_notify = result.all()

            for user in users_to_notify:
                # Отправляем сообщение
                header = "🚨 ЕКСТРЕНІ ВІДКЛЮЧЕННЯ 🚨\nГрафіки не діють!\nОстанній актуальний графік:\n\n"
                results = header + await get_yasno_data(user.groups)
                try:
                    await bot.send_message(user.id, results)
                except Exception as e:
                    logging.error(f"Failed to send message to {user.id}: {e}", exc_info=True)
                    print(f"Ошибка отправки пользователю {user.id}: {e}")
            return

        await session.execute(
            update(User)
            .where(User.last_status == "EmergencyShutdowns")
            .values(last_status="Normal")
        )
        await session.commit()
        #print("Go to updates!")
        notify = await updates(provider, lst, cur)
        #print("WE are back", notify)
        for list_user_and_update_message in notify:
            try:
                await bot.send_message(
                    list_user_and_update_message[0],
                    list_user_and_update_message[1]
                )
                await asyncio.sleep(RATE_LIMIT)
            except Exception as e:
                logging.error(f"Failed to send message to {list_user_and_update_message[0]}: {e}", exc_info=True)
                print(f"Ошибка отправки пользователю {list_user_and_update_message[0]}: {e}")

async def check_api():
    print("Start")
    last_api_state_cek = await load(PROVIDERS["CEK"]["file"])
    last_api_state_dtek = await load(PROVIDERS["DTEK"]["file"])

    current_data_cek = await get_from_api(PROVIDERS["CEK"]["code"], PROVIDERS["CEK"]["file"])
    current_data_dtek = await get_from_api(PROVIDERS["DTEK"]["code"], PROVIDERS["DTEK"]["file"])
    #current_data_dtek = await load("data/dtek1.json")

    # Вызов функции в основном цикле тоже через await
    await noti("ЦЕК", last_api_state_cek, current_data_cek)
    if current_data_cek.get("1.1", {}).get("today", {}).get("status" , "") == "EmergencyShutdowns":
        print("EmergencyShutdowns")
    else:
        await save(current_data_cek, PROVIDERS["CEK"]["file"])

    await noti("ДТЕК", last_api_state_dtek, current_data_dtek)
    if current_data_dtek.get("1.1", {}).get("today", {}).get("status" , "") == "EmergencyShutdowns":
        print("EmergencyShutdowns")
    else:
        #print("GOGoGO")
        await save(current_data_dtek, PROVIDERS["DTEK"]["file"])

async def alert_for_user():
    users = await get_all_users()
    alert_groups = await alert_groups_list()
    header = f"⚠️⚠️Нагадую!⚠️⚠️ \nЧерез 15 хвилин буде відключення вашої групи/груп:\n\n"

    for user in users:
        comparisons = []
        message = header
        if user.last_status == "EmergencyShutdowns":
            continue
        #comparisons = list(set(user.groups) & set(alert_groups))
        for i in user.groups:
            for j in alert_groups:
                if i == j: comparisons.append(i)
        if comparisons:
            for gp in comparisons:
                message += f"{gp[0]} {gp[1]}\n"
            try:
                await bot.send_message(user.id, message)
            except Exception as e:
                logging.error(f"Failed to send message to {user.id}: {e}", exc_info=True)
            await asyncio.sleep(RATE_LIMIT)

async def announcement_for_all_users():
    #as123()
    print("Start announcement for all users")
    try:
        with open("data/message.txt", "r", encoding="utf-8") as f:
            message = f.read()
    except FileNotFoundError:
        print("Файл data/message.txt не найден!")
        return
    #print(message)
    list_of_all_users = await load("data/list_of_all_users.txt")

    for user in list_of_all_users:
        try:
            await bot.send_message(user, message)
        except Exception as e:
            logging.error(f"Failed to send message to {user}: {e}", exc_info=True)
            print(f"Ошибка отправки пользователю {user}: {e}")

        await asyncio.sleep(RATE_LIMIT)
    if message:
        await save(message, f"data/updates/message_{datetime.now(KYIV_TZ).strftime('%d_%m_%Y_%H_%m_%s')}.txt")
    open("data/message.txt", "w").close()
    print("End announcement for all users")



async def main():
    #await init_db() pre alembic mechanism
    #await announcement_for_all_users()
    #try:
    #    print("Первичный сбор данных...")
    #    await check_api()
    #    print("Данные успешно подтянуты.")
    #except Exception as e:
    #    print(f"Ошибка при старте: {e}")

    #scheduler.add_job(alert_for_user, 'interval', minutes=REFRESH_INTERVAL_ALERT)
    #scheduler.add_job(check_api, 'interval', minutes=REFRESH_INTERVAL)

    #TEST
    #scheduler.add_job(parser_scheduler, 'interval', minutes=PARSER_REFRESH_INTERVAL_IN_MINUTES)
    await parser_scheduler() # init calling parser
    await notify_scheduler()

    scheduler.add_job(parser_scheduler, 'interval', minutes=PARSER_REFRESH_INTERVAL_IN_MINUTES)
    scheduler.add_job(notify_scheduler, 'interval', minutes=REFRESH_INTERVAL_ALERT)
    scheduler.start()

    await dp.start_polling(bot)


asyncio.run(main())

