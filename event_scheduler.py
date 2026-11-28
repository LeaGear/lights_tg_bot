from logger import log_function
from services import parsing_data_from_yasno_service, notify_updated_groups, emergency_outage_notification_service, \
    get_users_with_upcoming_on_off_outage_service


@log_function(logger_name="event")
async def parser_scheduler():
    dtek_changes = await parsing_data_from_yasno_service("ДТЕК")
    cek_changes = await parsing_data_from_yasno_service("ЦЕК")

    if dtek_changes.get("is_emergency_on") or cek_changes.get("is_emergency_on"):
        await emergency_outage_notification_service(is_emergency=True)

    if dtek_changes.get("is_emergency_off") and cek_changes.get("is_emergency_off"):
        await emergency_outage_notification_service(is_emergency=False)

    updated_groups = (dtek_changes.get("queue_changed") or []) + (cek_changes.get("queue_changed") or [])
    if not updated_groups:
        return
    await notify_updated_groups(updated_groups)

@log_function(logger_name="event")
async def notify_scheduler():
    await get_users_with_upcoming_on_off_outage_service(is_upcoming_off=True)
    await get_users_with_upcoming_on_off_outage_service(is_upcoming_off=False)