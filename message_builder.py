from data.config import KYIV_TZ

# <<<<<<<<<<< NEW FUNCTION FOR UPDATED BOT >>>>>>>>>

def _json_schedule_parser(slots) -> str | None:
    #print(slots)
    if slots is None:
        return "⚡ Наразі немає інформації про відключення ⚡\n"

    result = ""

    for slot in slots:
        if slot["type"] == "Definite":
            start = slot["start"]
            end = slot["end"]
            result += _time_zone_builder(start, end)
    if not result:
        return "⚡ Наразі немає інформації про відключення ⚡\n"

    return result

def _time_zone_builder(start, end):
    zone = (f"⚡ з {'0'if (start/60) < 10 else''}{int(start/60)}{':00'if start % 60 == 0 else':30' } до "
                    f"{'0'if (end/60) < 10 else''}{int(end/60)}{':00'if end % 60 == 0 else':30' }\n")
    return zone

async def build_groups_message(user_groups, header=""):
    result = ""
    result += header

    for group_data in user_groups:
        temp = f"{group_data.provider}-{group_data.queue}, "
        result += temp
    result = result[:-2]
    return result

async def build_schedule_body(provider, queue, schedule_json):
    message = (f"💡Група: {provider}-{queue}💡\n\n"
            #f"Графік відключень на сьогодні:\n"
                f"{_json_schedule_parser(schedule_json)}\n"
                )
    return message

async def construct_message_footer(dtek_datetime=None, cek_datetime=None) -> str:
    footer = ""
    if dtek_datetime is not None:
        footer += f"❇️Актуальність графіка ДТЕК: {dtek_datetime.astimezone(KYIV_TZ).strftime('%d.%m.%Y %H:%M')}\n"
    if cek_datetime is not None:
        footer += f"❇️Актуальність графіка ЦЕК: {cek_datetime.astimezone(KYIV_TZ).strftime('%d.%m.%Y %H:%M')}\n"
    return footer

async def construct_full_message(header="", body="", footer="") -> str:
    result = header + body + footer
    return result