import os
import pytz

from dotenv import load_dotenv

load_dotenv("data/.env")

TOKEN = os.getenv("TOKEN")
DB_URL = os.getenv("DB_PSQL_URL")
API_URL = "https://app.yasno.ua/api/blackout-service/public/shutdowns/regions/3/dsos/{code}/planned-outages"

PROVIDERS_CODE = {
    "ЦЕК":  "303",
    "ДТЕК": "301"
}

MESSAGE_HEADERS = {
    "actual_schedule" : "️⚡️⚡️Графік за твоїми підписками!⚡️⚡️\n\n\n",
    "changed_schedule" : "❗❗УВАГА ГРАФІК ЗМІНИВСЯ!❗❗\n\n",
    "subs_list" : "📜Ось список груп за якими ти слідкуєш!📜\n"

}

MESSAGE_TEMPLATES = {
    "emergency_outage_start" : "🚨 ЗАПРОВАДЖЕНІ ЕКСТРЕНІ ВІДКЛЮЧЕННЯ 🚨\nГрафіки не діють!",
    "emergency_outage_end" : "🟢 СКАСОВАНО ЕКСТРЕНІ ВІДКЛЮЧЕННЯ 🟢",
    "notify_upcoming_off" : "⛔️⚠️Нагадую!⚠️⛔️️\nЧерез 15 хвилин буде відключення групи/груп:\n\n",
    "notify_upcoming_on" : "❇️⚠️Нагадую!⚠️❇️\nЧерез 15 хвилин буде включення групи/груп:\n\n"
}

OUTAGE_STATUS = {
    "regular" : "ScheduleApplies",
    "emergency" : "EmergencyShutdowns",
    "waiting" : "WaitingForSchedule"
}

SLOT_TYPES = {
    "outage": "Definite",
    "not_outage": "NotPlanned"
}

KYIV_TZ = pytz.timezone('Europe/Kyiv')

USERS_UPDATED_COUNT = 25

NOTIFY_TIME_DELTA = 15 #minutes

RATE_LIMIT = 0.05
PARSER_REFRESH_INTERVAL_IN_MINUTES = 5 #minutes
REFRESH_INTERVAL_ALERT = 1 #minute