"""Agrupa las lecturas anómalas seguidas de un equipo en incidentes.

Un incidente se abre con la misma cantidad de anomalías seguidas que
dispara la alerta de Telegram, y empieza en la primera de ellas. Se
cierra con la primera lectura dentro del rango.
"""

import logging
import math
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.incident import (
    Incident,
    IncidentCause,
    IncidentEndReason,
)
from app.models.reading import Reading
from app.models.sensor import Sensor, resolve_temp_range
from app.services.alert_policy import REQUIRED_CONSECUTIVE_ANOMALIES

logger = logging.getLogger(__name__)

# Cuánto antes del inicio se busca una puerta abierta o un corte de datos.
CAUSE_LOOKBACK = timedelta(minutes=5)


def has_data_gap(previous: datetime, current: datetime) -> bool:
    """Indica si pasó demasiado tiempo para tratar dos lecturas como seguidas."""
    return (current - previous) > timedelta(
        seconds=settings.incident_max_gap_seconds
    )


def _deviation(temperature: float, min_temp: float, max_temp: float) -> float:
    return max(min_temp - temperature, temperature - max_temp)


def infer_probable_cause(
    first_anomaly: Reading,
    readings: list[Reading],
    min_temp: float,
) -> IncidentCause:
    """Estima la causa con las lecturas previas y las que abren el incidente.

    Es una orientación basada en reglas simples, no un diagnóstico.
    """
    if first_anomaly.temperature < min_temp:
        return IncidentCause.EXCESO_FRIO

    if any(reading.door_open for reading in readings):
        return IncidentCause.PUERTA_ABIERTA

    offline_limit = timedelta(seconds=settings.sensor_offline_seconds)

    if any(
        right.timestamp - left.timestamp > offline_limit
        for left, right in zip(readings, readings[1:])
    ):
        return IncidentCause.CORTE_ENERGIA

    if all(reading.door_open is None for reading in readings):
        return IncidentCause.SIN_DETERMINAR

    return IncidentCause.FALLA_EQUIPO


def _readings_before(db: Session, first: Reading) -> list[Reading]:
    """Lecturas de la ventana previa, más la última anterior a ella."""
    base = db.query(Reading).filter(
        Reading.sensor_id == first.sensor_id,
        Reading.id < first.id,
    )
    window_start = first.timestamp - CAUSE_LOOKBACK

    recent = (
        base.filter(Reading.timestamp >= window_start)
        .order_by(Reading.id.asc())
        .all()
    )

    if recent:
        return recent

    # Sin lecturas en la ventana: la anterior solo sirve para ver el corte,
    # no para saber cómo estaba la puerta.
    previous = base.order_by(Reading.id.desc()).first()

    if previous is None:
        return []

    return [Reading(timestamp=previous.timestamp, door_open=None)]


def _open_incident(
    db: Session,
    sensor: Sensor,
    run: list[Reading],
) -> Incident:
    min_temp, max_temp = resolve_temp_range(sensor)

    incident = Incident(
        sensor_id=sensor.id,
        started_at=run[0].timestamp,
        last_anomaly_at=run[-1].timestamp,
        readings_count=len(run),
        peak_temperature=max(
            (reading.temperature for reading in run),
            key=lambda value: _deviation(value, min_temp, max_temp),
        ),
        min_temp=min_temp,
        max_temp=max_temp,
        probable_cause=infer_probable_cause(
            run[0],
            [*_readings_before(db, run[0]), *run],
            min_temp,
        ).value,
    )

    db.add(incident)
    db.flush()

    return incident


def _extend_incident(incident: Incident, reading: Reading) -> None:
    incident.last_anomaly_at = reading.timestamp
    incident.readings_count += 1
    incident.peak_temperature = max(
        incident.peak_temperature,
        reading.temperature,
        key=lambda value: _deviation(
            value, incident.min_temp, incident.max_temp
        ),
    )


def _close_incident(
    db: Session,
    incident: Incident,
    ended_at: datetime,
    reason: IncidentEndReason,
) -> None:
    incident.ended_at = ended_at
    incident.end_reason = reason.value
    db.flush()


def _advance(
    db: Session,
    sensor: Sensor,
    reading: Reading,
    incident: Incident | None,
    get_run: Callable[[], list[Reading]],
) -> Incident | None:
    """Aplica una lectura y devuelve el incidente que queda abierto."""
    if incident is not None and has_data_gap(
        incident.last_anomaly_at, reading.timestamp
    ):
        # No se sabe qué pasó en el medio: termina en el último dato.
        _close_incident(
            db,
            incident,
            incident.last_anomaly_at,
            IncidentEndReason.SIN_DATOS,
        )
        incident = None

    if incident is not None:
        if reading.is_anomaly:
            _extend_incident(incident, reading)
            return incident

        _close_incident(
            db,
            incident,
            reading.timestamp,
            IncidentEndReason.RECUPERADO,
        )
        return None

    if not reading.is_anomaly:
        return None

    run = get_run()

    if len(run) < REQUIRED_CONSECUTIVE_ANOMALIES:
        return None

    return _open_incident(db, sensor, run)


def _get_open_incident(db: Session, sensor_id: str) -> Incident | None:
    return (
        db.query(Incident)
        .filter(
            Incident.sensor_id == sensor_id,
            Incident.ended_at.is_(None),
        )
        .order_by(Incident.id.desc())
        .first()
    )


def _get_current_run(db: Session, reading: Reading) -> list[Reading]:
    """Anomalías seguidas que terminan en ``reading``, en orden."""
    query = db.query(Reading).filter(
        Reading.sensor_id == reading.sensor_id,
        Reading.id <= reading.id,
    )

    last_incident = (
        db.query(Incident)
        .filter(Incident.sensor_id == reading.sensor_id)
        .order_by(Incident.id.desc())
        .first()
    )

    if last_incident is not None:
        query = query.filter(
            Reading.timestamp > last_incident.last_anomaly_at
        )

    latest = (
        query.order_by(Reading.id.desc())
        .limit(REQUIRED_CONSECUTIVE_ANOMALIES)
        .all()
    )

    run: list[Reading] = []

    for item in latest:
        if not item.is_anomaly:
            break

        if run and has_data_gap(item.timestamp, run[-1].timestamp):
            break

        run.append(item)

    return run[::-1]


def register_reading(
    db: Session,
    sensor: Sensor,
    reading: Reading,
) -> Incident | None:
    """Actualiza los incidentes con una lectura nueva, sin hacer commit."""
    db.flush()

    return _advance(
        db,
        sensor,
        reading,
        _get_open_incident(db, sensor.id),
        lambda: _get_current_run(db, reading),
    )


def close_for_deactivated_sensor(db: Session, sensor_id: str) -> None:
    """Cierra el incidente abierto de un sensor que se desactiva."""
    incident = _get_open_incident(db, sensor_id)

    if incident is not None:
        _close_incident(
            db,
            incident,
            incident.last_anomaly_at,
            IncidentEndReason.SENSOR_DESACTIVADO,
        )


def backfill_incidents(db: Session) -> int:
    """Arma los incidentes del historial previo a que existiera la tabla.

    Solo actúa si todavía no hay ninguno, así que es seguro llamarla en
    cada arranque.
    """
    if db.query(Incident.id).first() is not None:
        return 0

    sensor_ids = [
        sensor_id
        for (sensor_id,) in db.query(Reading.sensor_id)
        .filter(Reading.is_anomaly.is_(True))
        .distinct()
    ]

    for sensor_id in sensor_ids:
        sensor = db.get(Sensor, sensor_id)

        if sensor is None:
            continue

        incident: Incident | None = None
        run: list[Reading] = []

        readings = (
            db.query(Reading)
            .filter(Reading.sensor_id == sensor_id)
            .order_by(Reading.id.asc())
            .yield_per(settings.readings_db_batch_size)
        )

        for reading in readings:
            if run and has_data_gap(run[-1].timestamp, reading.timestamp):
                run = []

            run = [*run, reading] if reading.is_anomaly else []
            incident = _advance(
                db, sensor, reading, incident, lambda: run
            )

            if incident is not None:
                run = []

    db.commit()

    created = db.query(Incident).count()

    if created:
        logger.info(
            "Se armaron %d incidentes a partir del historial.",
            created,
        )

    return created


def get_incidents_page(
    db: Session,
    page: int,
    page_size: int,
    sensor_id: str | None = None,
    is_open: bool | None = None,
) -> tuple[list[Incident], dict]:
    query = db.query(Incident)

    if sensor_id:
        query = query.filter(Incident.sensor_id == sensor_id)

    if is_open is not None:
        query = query.filter(
            Incident.ended_at.is_(None)
            if is_open
            else Incident.ended_at.is_not(None)
        )

    total_items = query.count()

    incidents = (
        query.options(joinedload(Incident.sensor))
        .order_by(Incident.started_at.desc(), Incident.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return incidents, {
        "page": page,
        "page_size": page_size,
        "total_items": total_items,
        "total_pages": math.ceil(total_items / page_size),
    }
