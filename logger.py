import os
import sys
import asyncio
import colorlog
import functools
import logging
import hashlib

from datetime import datetime
from logging.handlers import RotatingFileHandler

from data.config import KYIV_TZ


def format_time(record, datefmt=None):
    ct = datetime.fromtimestamp(record.created, tz=KYIV_TZ)
    return ct.strftime(datefmt or "%Y-%m-%d %H:%M:%S")


os.makedirs("logs", exist_ok=True)

logger = logging.getLogger("main_logger")
logger.setLevel(logging.INFO)

if not logger.handlers:
    file_formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")

    console_formatter = colorlog.ColoredFormatter(
        "%(log_color)s%(asctime)s - %(name)-20s%(reset)s - %(levelname)-8s%(reset)s - %(message)s",
        log_colors = {
            'DEBUG': 'cyan',
            'INFO': 'green',
            'WARNING': 'yellow',
            'ERROR': 'red',
            'CRITICAL': 'red,bg_white',
        }
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(console_formatter)
    console_formatter.formatTime = format_time
    logger.addHandler(console_handler)

    file_handler = RotatingFileHandler(
        os.path.join("logs", 'app.log'),
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8"
    )

    file_handler.setFormatter(file_formatter)
    file_formatter.formatTime = format_time
    logger.addHandler(file_handler)


def make_fn_code(name: str, length: int = 6) -> str:
    return hashlib.sha256(name.encode("utf-8")).hexdigest().upper()[:length]

#function to dave space in logs
def clean_arg(arg):
    if isinstance(arg, dict):
        if len(arg) > 5:
            return f"[Dict with {len(arg)} keys (hidden to save space)]"
        return arg
    elif isinstance(arg, list):
        if len(arg) > 5:
            return f"[List with {len(arg)} items (hidden to save space)]"
        return arg
    elif isinstance(arg, str) and len(arg) > 200:
        return f"{arg[:100]}... [Truncated, total length: {len(arg)}]"
    return arg

def log_function(_func = None, *, logger_name: str = "main"):
    log = logger if logger_name == "main" else logging.getLogger(f"main_logger.{logger_name}")

    def decorator(func):
        code = make_fn_code(func.__name__)
        where = f"<<{func.__name__}: {func.__code__.co_firstlineno}>>"

        def start(args, kwargs):
            a = [clean_arg(x) for x in args]
            k = {key:clean_arg(v) for (key, v) in kwargs.items()}
            log.info(f"#{code} - START - {where} with args - {a}, kwargs - {k}")

        def ok():
           log.info(f"#{code} - END   - Successfully finished - {where}")

        def fail(e):
            log.error(f"#{code} - END   - CRITICAL ERROR in function -  {where}. Error: {e}", exc_info=True)

        #Check for async or sync function
        if asyncio.iscoroutinefunction(func):
            #Handler if async function
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                start(args, kwargs)
                try:
                    result = await func(*args, **kwargs) # FOR async functions
                    ok()
                    return result
                except Exception as e:
                    fail(e)
                    return None
        else:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                start(args, kwargs)
                try:
                    result = func(*args, **kwargs) # FOR sync functions
                    ok()
                    return result
                except Exception as e:
                    fail(e)
                    return None
        return wrapper

    return decorator(_func) if _func else decorator