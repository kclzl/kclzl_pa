import os
import logging
import datetime as dt
from zoneinfo import ZoneInfo
from collections import defaultdict
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler

from landtransportsg import PublicTransport
from landtransportsg.public_transport import BusArrivalDict

from dotenv import load_dotenv

logger = logging.getLogger(__name__)
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

sgt = ZoneInfo("Asia/Singapore")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_message(chat_id=update.effective_chat.id, text="I'm a bot, please talk to me!")

async def go_mrt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Command that returns a list of sorted bus timings for Blk 612 bus stop."""
    client = PublicTransport(os.getenv('LTA_API_KEY'))
    logger.info(f"LTA Client initialised: {client}")
    arrival_info: BusArrivalDict = client.bus_arrival('78049')
    await context.bot.send_message(chat_id=update.effective_chat.id, text=await build_response(arrival_info))

async def time_to_arrival(eta: str) -> int:
    """Get the time to arrival in minutes. Calculated as difference between ETA and current time."""
    eta_dt = dt.datetime.fromisoformat(eta) # eta in ISO-8601 format
    delta = eta_dt - dt.datetime.now(tz=sgt)
    return int(delta.total_seconds() // 60)

async def build_response(arrival_info: BusArrivalDict) -> str:
    """Construct a message to be returned to user."""
    arrival_timings = defaultdict(list) # {"<svc_num>": [<next>, <next2>]}
    for service in arrival_info["Services"]:
        svc_num = service["ServiceNo"]
        logger.info(f"Processing Bus Service No. {svc_num}:")
        if svc_num:
            arrival_timings[svc_num] = [
                await time_to_arrival(service['NextBus']['EstimatedArrival']),
                await time_to_arrival(service['NextBus2']['EstimatedArrival'])
            ]
            logger.info(f"Bus arriving in {arrival_timings[svc_num][0]}min (next bus: {arrival_timings[svc_num][1]}min)")
    sorted_arrival_timings = dict(sorted(arrival_timings.items(), key=lambda item: item[1][0]))
    logger.info(f"Arrival timings (sorted): {sorted_arrival_timings}")
    response = f"⏰ {dt.datetime.now().strftime("%H:%M")}\n"
    for svc_num, timing in sorted_arrival_timings.items():
        response += f"Bus {svc_num}: {timing[0]}min ({timing[1]}min)\n"
    return response

if __name__ == '__main__':
    load_dotenv()
    application = ApplicationBuilder().token(os.getenv('TELEGRAM_BOT_TOKEN')).build()
    
    start_handler = CommandHandler('start', start)
    go_mrt_handler = CommandHandler('go_mrt', go_mrt)
    application.add_handler(start_handler)
    application.add_handler(go_mrt_handler)
    
    application.run_polling()