import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

TELEGRAM_API_URL = (
    "https://api.telegram.org/bot{token}/sendMessage"
)


async def send_telegram_alert(message: str) -> bool:
    if (
        not settings.telegram_bot_token
        or not settings.telegram_chat_id
    ):
        logger.warning(
            "Telegram no configurado "
            "(falta token o chat_id); alerta no enviada."
        )
        return False

    url = TELEGRAM_API_URL.format(
        token=settings.telegram_bot_token
    )

    payload = {
        "chat_id": settings.telegram_chat_id,
        "text": message,
        "parse_mode": "Markdown",
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                url,
                json=payload,
            )

            response.raise_for_status()

            response_data = response.json()

            message_id = (
                response_data
                .get("result", {})
                .get("message_id")
            )

            logger.info(
                "Telegram aceptó la alerta | message_id=%s",
                message_id,
            )

            return True

    except httpx.HTTPStatusError as exc:
        logger.error(
            "Telegram rechazó la alerta | "
            "status=%s | respuesta=%s",
            exc.response.status_code,
            exc.response.text,
        )

    except httpx.RequestError as exc:
        logger.error(
            "Error de conexión con Telegram: %s",
            exc,
        )

    return False


def build_alert_message(
    sensor_id: str,
    temperature: float,
    humidity: float | None,
    door_open: bool | None,
    min_temp: float,
    max_temp: float,
) -> str:
    humidity_text = (
        f"{humidity:.2f} %"
        if humidity is not None
        else "sin dato"
    )

    if door_open is None:
        door_text = "sin dato"
    else:
        door_text = "abierta" if door_open else "cerrada"

    return (
        "⚠️ *ALERTA DE ANOMALÍA*\n\n"
        f"Sensor: *{sensor_id}*\n"
        f"🌡️ Temperatura: {temperature:.2f} °C\n"
        f"📊 Rango permitido: {min_temp:.2f} - {max_temp:.2f} °C\n"
        f"💧 Humedad: {humidity_text}\n"
        f"🚪 Puerta: {door_text}\n\n"
        "La temperatura quedó fuera del rango "
        "de operación del equipo."
    )


def build_sensor_status_message(
    sensor_id: str,
    sensor_name: str,
    is_active: bool,
) -> str:
    if is_active:
        return (
            "✅ *SENSOR ACTIVADO*\n\n"
            f"Sensor: *{sensor_id}*\n"
            f"Equipo: *{sensor_name}*\n\n"
            "El sensor volvió a estar activo y puede recibir lecturas."
        )

    return (
        "⛔ *SENSOR DESACTIVADO*\n\n"
        f"Sensor: *{sensor_id}*\n"
        f"Equipo: *{sensor_name}*\n\n"
        "El sensor fue desactivado. "
        "Las nuevas lecturas serán rechazadas por el backend."
    )