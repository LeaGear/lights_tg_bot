import httpx
import json

from data.config import PROVIDERS_CODE, API_URL
from logger import log_function

@log_function(logger_name="parser")
async def get_provider_schedule_from_api(provider):
    provider_code = PROVIDERS_CODE.get(provider)
    if provider_code is None:
        raise ValueError(f"Unknown provider: {provider}")

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(API_URL.format(code=provider_code))
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as e:
        print(f"[{provider}] API error: {e}")
        return None


async def temp_tester_parser(provider): # data for test
    if provider == "ДТЕК":
        with open("dtek.json", "r") as f:
            return json.load(f)
    elif provider == "ЦЕК":
        with open("cek.json", "r") as f:
            return json.load(f)
    else:
        raise ValueError(f"Unknown provider: {provider}")