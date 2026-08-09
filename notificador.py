import os
import requests
import logging

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # Se python-dotenv non está instalado (ex: en Windows portátil), ignórao

def enviar_telegram(mensaxe: str):
    """Envia unha mensaxe ao bot de Telegram lendo as credenciais desde .env."""
    try:
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat_id = os.getenv("TELEGRAM_CHAT_ID")
        
        if not token or not chat_id:
            logging.warning("⚠️ No .env faltan TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID.")
            return

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": mensaxe,
            "parse_mode": "HTML"
        }
        requests.post(url, json=payload, timeout=2)
    except Exception as e:
        logging.error(f"⚠️ Erro ao enviar notificación por Telegram: {e}")