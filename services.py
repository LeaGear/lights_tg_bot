import json
import hashlib
import asyncio

from datetime import datetime

from data.config import MESSAGE_HEADERS, OUTAGE_STATUS, MESSAGE_TEMPLATES, USERS_UPDATED_COUNT, SLOT_TYPES, \
    NOTIFY_TIME_DELTA, KYIV_TZ, RATE_LIMIT
from bot_instance import bot
from crud import (add_user_db, get_user_groups_db, add_user_subs_db,
                  delete_user_subscription_db, delete_all_user_subscriptions_db, update_today_schedule_info_db,
                  get_data_for_notify_db, update_provider_metadata_db, get_providers_update_time_db,
                  get_users_tg_id_list_db,
                  update_users_last_notify_hash_db, get_providers_queue_list_db,
                  get_users_with_upcoming_on_off_outage_db)
from message_builder import build_groups_message, build_schedule_body, construct_full_message, construct_message_footer
from exceptions import UnknownGroupError
from yasno_parser import get_provider_schedule_from_api
from logger import log_function, logger

def _calculate_schedule_data_hash(schedule_data: dict) -> str:
    json_str = json.dumps(schedule_data, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(json_str.encode('utf-8')).hexdigest()

@log_function(logger_name="service")
def _current_time_threshold() -> int:
    now = datetime.now(KYIV_TZ)
    current_minute = now.hour * 60 + now.minute
    time_threshold = NOTIFY_TIME_DELTA + current_minute
    return time_threshold

@log_function(logger_name="service")
async def add_user_service(tg_id: int):
    user = await add_user_db(telegram_id=tg_id)
    return user

@log_function(logger_name="service")
async def get_user_groups_list_service(tg_id: int) -> list:
    user_groups = await get_user_groups_db(tg_id)
    if not user_groups:
        return []
    return [f"{user_group.provider}-{user_group.queue}" for user_group in user_groups]

@log_function(logger_name="service")
async def get_user_groups_message_service(tg_id: int) -> str | None:
    user_groups = await get_user_groups_db(tg_id)
    if not user_groups:
        return None
    message = await build_groups_message(user_groups, header=MESSAGE_HEADERS["subs_list"])
    return message

@log_function(logger_name="service")
async def get_message_user_schedule_service(tg_id: int) -> str | None:
    body = ""
    user_groups = await get_user_groups_db(tg_id)
    if not user_groups:
        return None
    for user_group in user_groups:
        temp = await build_schedule_body(
            provider=user_group.provider,
            queue=user_group.queue,
            schedule_json=user_group.today_schedule_json
        )
        body += temp
    providers_datetime = await get_providers_update_time_db()
    footer = await construct_message_footer(dtek_datetime=providers_datetime["ДТЕК"], cek_datetime=providers_datetime["ЦЕК"])
    message = await construct_full_message(header=MESSAGE_HEADERS["actual_schedule"], body=body, footer=footer)
    return message

@log_function(logger_name="service")
async def update_user_subscriptions_service(tg_id: int, groups_queue: list, provider: str) -> str | None:
    try:
        for queue in groups_queue:
            await add_user_subs_db(tg_id, queue, provider)
        return await get_user_groups_message_service(tg_id)

    except UnknownGroupError:
        logger.error(f"Unknown group: {provider}-{groups_queue}")
        return 'error'

@log_function(logger_name="service")
async def delete_user_subscription_service(telegram_id: int, group: str):
    group_data = group.split("-") #GROUP DATA LIKE -> ['ЦЕК', '1.1'] ['provider', 'queue']
    provider = group_data[0]
    queue = group_data[1]
    response = await delete_user_subscription_db(telegram_id=telegram_id, queue=queue, provider=provider)
    return response

@log_function(logger_name="service")
async def delete_all_user_subscriptions_service(telegram_id):
    db_resp = await delete_all_user_subscriptions_db(telegram_id)
    return db_resp

@log_function(logger_name="service")
async def update_today_schedule_info_service(provider, data):
    update_package = []
    for queue, value in data.items():
        if not isinstance(value, dict):
            logger.warning(f"Data format is not dict -> {value}")
            continue
        today_slots = value.get("today").get("slots")
        if today_slots is None:
            logger.warning(f"Outage schedule haven`t slots -> {today_slots}")
            continue
        upcoming_on_of = await get_upcoming_on_off_timing_service(today_slots)

        data_hash = _calculate_schedule_data_hash(today_slots)
        temp = {
            "provider": provider,
            "queue": queue,
            "data_json" : today_slots,
            "data_hash" : data_hash,
        }
        temp |= upcoming_on_of
        update_package.append(temp)

    return await update_today_schedule_info_db(update_package)

@log_function(logger_name="service")
async def update_provider_metadata_service(provider_name, data) -> dict:
    updated_on = data.get("1.1").get("updatedOn")
    updated_time = datetime.fromisoformat(updated_on)
    outage_status = data.get("1.1").get("today").get("status")
    if outage_status == OUTAGE_STATUS["emergency"]:
        logger.warning("Emergency outage")
        emergency_status = True
    else:
        emergency_status = False
    old_emergency_value = await update_provider_metadata_db(provider_name=provider_name, updated_on=updated_time, is_emergency=emergency_status)

    return {
        "is_emergency_on": (not old_emergency_value and emergency_status),
        "is_emergency_end": (old_emergency_value and not emergency_status),
        "is_emergency_continue" : old_emergency_value and emergency_status
    }

@log_function(logger_name="service")
async def get_upcoming_on_off_timing_service(queue_slots: list) -> dict:

    time_threshold = _current_time_threshold()
    result = {
        "upcoming_off" : None,
        "upcoming_on" : None
    }
    for slot in queue_slots:
        if slot.get("type") == SLOT_TYPES.get("outage"):
            data_off = slot.get("start")
            data_on = slot.get("end")
            if data_off >= time_threshold and result.get("upcoming_off") is None:
                result["upcoming_off"] = data_off

            if data_on >= time_threshold and result.get("upcoming_on") is None:
                result["upcoming_on"] = data_on

            if None not in result.values():
                break

    return result


@log_function(logger_name="service")
async def parsing_data_from_yasno_service(provider_name) -> dict:
    data = await get_provider_schedule_from_api(provider_name)
    #data = await temp_tester_parser(provider_name) #DATA FOR TESTING
    if data is None:
        logger.error(f"Provider {provider_name} API returned empty data")
        raise Exception(f"Provider {provider_name} API error")

    provider_status = await update_provider_metadata_service(provider_name=provider_name, data=data)
    if provider_status.get("is_emergency_continue") or provider_status.get("is_emergency_on"):
        logger.warning("Emergency outage started or continue")
        queue_changed = []
    else:
        queue_changed = await update_today_schedule_info_service(provider=provider_name, data=data)

    provider_status["queue_changed"] = queue_changed
    return provider_status

@log_function(logger_name="service")
async def get_full_data_for_notify_service(groups_list: list[dict]) -> dict[int, dict]:
    answer = {}
    actual_data = await get_data_for_notify_db(groups_list)
    providers_datetime = await get_providers_update_time_db()
    footer = await construct_message_footer(dtek_datetime=providers_datetime["ДТЕК"],
                                            cek_datetime=providers_datetime["ЦЕК"])
    for notify in actual_data:
        user_tg_id = notify["telegram_id"]
        message_body = await build_schedule_body(
            provider=notify["provider"],
            queue=notify["queue"],
            schedule_json=notify["today_schedule_json"]
        )

        group_hash_pair = {
            "user_id" : notify["user_id"],
            "group_id": notify["group_id"],
            "new_hash" : notify["today_schedule_hash"]
        }

        if user_tg_id in answer.keys():
            answer[user_tg_id]["message"] += message_body
            answer[user_tg_id]["new_hash_data"].append(group_hash_pair)
        else:
            temp = {
                "message" : message_body,
                "new_hash_data" : [group_hash_pair]
            }
            answer[user_tg_id] = temp

    for entry in answer.values():
        entry["message"] = await construct_full_message(
            header=MESSAGE_HEADERS["changed_schedule"],
            body=entry["message"],
            footer=footer,
        )
    return answer

@log_function(logger_name="service")
async def notify_updated_groups(groups_list: list[dict]):
    notified_users = [] # list[list[dict]]
    notify_list = await get_full_data_for_notify_service(groups_list)

    for tg_id ,value in notify_list.items():
        await bot.send_message(tg_id, value["message"])
        notified_users.append(value["new_hash_data"])
        if len(notified_users) == USERS_UPDATED_COUNT:
            await update_users_last_notify_hash_db(notified_users)
            notified_users = []
        await asyncio.sleep(RATE_LIMIT)

    if notified_users:
        await update_users_last_notify_hash_db(notified_users)

@log_function(logger_name="service")
async def emergency_outage_notification_service(is_emergency: bool = False):
    all_users = await get_users_tg_id_list_db()
    if is_emergency:
        emergency_message = MESSAGE_TEMPLATES["emergency_outage_start"]
    else:
        emergency_message = MESSAGE_TEMPLATES["emergency_outage_end"]
    for user_tg_id in all_users:
        try:
            await bot.send_message(user_tg_id, emergency_message)
        except Exception as e:
            logger.error(f"Can`t send message to {user_tg_id}: {e}")
        await asyncio.sleep(RATE_LIMIT)

@log_function(logger_name="service")
async def get_providers_queue_list_service(provider_name: str) -> list[str]:
    queues_list = await get_providers_queue_list_db(provider_name)
    return queues_list

@log_function(logger_name="service")
async def get_users_with_upcoming_on_off_outage_service(is_upcoming_off: bool = True):
    result = {}
    time_threshold = _current_time_threshold()
    info = await get_users_with_upcoming_on_off_outage_db(time_threshold=time_threshold, is_upcoming_off=is_upcoming_off)
    if is_upcoming_off:
        message = MESSAGE_TEMPLATES["notify_upcoming_off"]
    else:
        message = MESSAGE_TEMPLATES["notify_upcoming_on"]
    for item in info:
        group = f"{item['provider']} {item['queue']}, "
        if item["telegram_id"] not in result.keys():
            result[item["telegram_id"]] = message + group
        else:
            result[item["telegram_id"]] += group

    for key, value in result.items():
        try:
            await bot.send_message(key, value[:-2])
        except Exception as e:
            logger.error(f"Can`t send message to {key}: {e}")
        await asyncio.sleep(RATE_LIMIT)