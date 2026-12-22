import logging

from app.core.exceptions import (
    InactiveSensorError,
    SensorNotFoundError,
)
from app.core.time import utc_now_naive
from app.db.session import SessionLocal
from app.models.reading import Reading
from app.models.sensor import Sensor, resolve_temp_range
from app.schemas.reading import SensorReadingIn
from app.services.alert_policy import (
    reset_sensor_alert,
    should_notify_anomaly,
)
from app.services.incident_service import has_data_gap, register_reading
from app.services.telegram_bot import (
    build_alert_message,
    send_telegram_alert,
)
from app.websocket.manager import manager

logger = logging.getLogger(__name__)


async def process_reading(payload: dict) -> dict:
    data = SensorReadingIn(**payload)

    db = SessionLocal()

    try:
        sensor = db.get(Sensor, data.sensor_id)

        if sensor is None:
            raise SensorNotFoundError(data.sensor_id)

        if not sensor.is_active:
            raise InactiveSensorError(data.sensor_id)

        min_temp, max_temp = resolve_temp_range(sensor)

        is_anomaly = not (
            min_temp <= data.temperature <= max_temp
        )

        current_time = utc_now_naive()

        reading = Reading(
            timestamp=current_time,
            sensor_id=sensor.id,
            temperature=data.temperature,
            humidity=data.humidity,
            door_open=data.door_open,
            is_anomaly=is_anomaly,
        )

        # Después de un corte largo de datos, la cuenta de anomalías
        # seguidas arranca de cero, igual que en los incidentes.
        if sensor.last_seen_at is not None and has_data_gap(
            sensor.last_seen_at, current_time
        ):
            reset_sensor_alert(sensor.id)

        sensor.last_seen_at = current_time

        db.add(reading)
        register_reading(db, sensor, reading)
        db.commit()
        db.refresh(reading)

        record = {
            "id": reading.id,
            "timestamp": reading.timestamp.isoformat(),
            "sensor_id": reading.sensor_id,
            "temperature": reading.temperature,
            "humidity": reading.humidity,
            "door_open": reading.door_open,
            "is_anomaly": reading.is_anomaly,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

    await manager.broadcast(record)

    # Se evalúa con CADA lectura (también las normales) para que el
    # contador de anomalías consecutivas se reinicie al recuperarse.
    should_notify = should_notify_anomaly(
        record["sensor_id"],
        record["is_anomaly"],
    )

    if record["is_anomaly"]:
        logger.warning(
            "Temperatura fuera de rango | "
            "sensor=%s | temp=%.2f | rango=%.2f-%.2f | "
            "hum=%s | puerta=%s",
            record["sensor_id"],
            record["temperature"],
            min_temp,
            max_temp,
            record["humidity"],
            record["door_open"],
        )

        if should_notify:
            message = build_alert_message(
                sensor_id=record["sensor_id"],
                temperature=record["temperature"],
                humidity=record["humidity"],
                door_open=record["door_open"],
                min_temp=min_temp,
                max_temp=max_temp,
            )

            sent = await send_telegram_alert(message)

            if sent:
                logger.info(
                    "Alerta enviada a Telegram | "
                    "sensor=%s | lectura=%s",
                    record["sensor_id"],
                    record["id"],
                )

    else:
        logger.info(
            "Lectura dentro del rango del equipo | "
            "sensor=%s | temp=%.2f | rango=%.2f-%.2f",
            record["sensor_id"],
            record["temperature"],
            min_temp,
            max_temp,
        )

    return record
