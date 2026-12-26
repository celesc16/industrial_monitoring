import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.sensor import EquipmentType, Sensor
from app.models.user import Role, User

logger = logging.getLogger(__name__)


INITIAL_SENSORS = [
    {
        "id": "SENSOR-001",
        "name": "Heladera de vacunas",
        "location": "Sala de vacunación - Piso 1",
        "description": (
            "Heladera de storage de vacunas, "
            "rango de 2 a 8 °C."
        ),
        "equipment_type": EquipmentType.REFRIGERADOR.value,
        "min_temp": 2.0,
        "max_temp": 8.0,
        "calibrated_at": datetime(2026, 8, 12, 9, 0, 0),
    },
    {
        "id": "SENSOR-002",
        "name": "Cámara de depósito",
        "location": "Depósito central",
        "description": (
            "Cámara de frío para insumos, "
            "rango de 8 a 15 °C."
        ),
        "equipment_type": EquipmentType.CAMARA_FRIA.value,
        "min_temp": 8.0,
        "max_temp": 15.0,
        "calibrated_at": datetime(2026, 7, 30, 10, 30, 0),
    },
    {
        "id": "SENSOR-003",
        "name": "Heladera de laboratorio",
        "location": "Laboratorio de análisis",
        "description": (
            "Heladera de reactivos e insumos de laboratorio, "
            "rango de 2 a 8 °C."
        ),
        "equipment_type": EquipmentType.REFRIGERADOR.value,
        "min_temp": 2.0,
        "max_temp": 8.0,
        "calibrated_at": None,
    },
    {
        "id": "SENSOR-004",
        "name": "Cámara de distribución",
        "location": "Centro de distribución - Turno noche",
        "description": (
            "Cámara de distribución secundaria, "
            "rango de 8 a 15 °C."
        ),
        "equipment_type": EquipmentType.CAMARA_FRIA.value,
        "min_temp": 8.0,
        "max_temp": 15.0,
        "calibrated_at": datetime(2026, 6, 15, 8, 0, 0),
    },
    {
        "id": "SENSOR-005",
        "name": "Sala de ambiente controlado",
        "location": "Almacén de insumos - Sala 2",
        "description": (
            "Sala con climatización controlada, "
            "rango de 15 a 30 °C."
        ),
        "equipment_type": EquipmentType.AMBIENTE_CONTROLADO.value,
        "min_temp": 15.0,
        "max_temp": 30.0,
        "calibrated_at": None,
    },
]


def seed_sensors(db: Session) -> None:
    sensors_to_create = []
    sensors_to_update = []

    for sensor_data in INITIAL_SENSORS:
        sensor = db.get(Sensor, sensor_data["id"])

        if sensor is None:
            sensors_to_create.append(
                Sensor(**sensor_data)
            )
            continue

        # Equipos cargados antes de existir el tipo de equipo.
        if not sensor.equipment_type:
            sensor.equipment_type = sensor_data["equipment_type"]
            sensor.min_temp = sensor_data["min_temp"]
            sensor.max_temp = sensor_data["max_temp"]
            sensors_to_update.append(sensor)

    if not sensors_to_create and not sensors_to_update:
        logger.info("Los sensores iniciales ya se encuentran registrados.")
        return

    db.add_all(sensors_to_create)
    db.commit()

    logger.info(
        "Se registraron %d sensores iniciales.",
        len(sensors_to_create),
    )

    if sensors_to_update:
        logger.info(
            "Se actualizaron %d equipos con su tipo y rango.",
            len(sensors_to_update),
        )


# Cuentas demo para que un evaluador pueda probar la plataforma sin
# registrarse. La misma contraseña se usa para los dos roles.
DEMO_USERS = [
    {
        "email": "admin@demo.com",
        "password": "1234",
        "role": Role.ADMIN,
    },
    {
        "email": "operario@demo.com",
        "password": "1234",
        "role": Role.VIEWER,
    },
]


def warn_existing_demo_users(db: Session) -> None:
    """Avisa si quedaron cuentas demo de un arranque anterior."""
    emails = [user_data["email"] for user_data in DEMO_USERS]

    if db.query(User.id).filter(User.email.in_(emails)).first():
        logger.warning(
            "SEED_DEMO_USERS está desactivado, pero la base ya tiene "
            "cuentas demo y siguen funcionando."
        )


def seed_users(db: Session) -> None:
    users_to_create = []

    for user_data in DEMO_USERS:
        user = (
            db.query(User)
            .filter(User.email == user_data["email"])
            .first()
        )

        if user is not None:
            continue

        users_to_create.append(
            User(
                email=user_data["email"],
                hashed_password=hash_password(
                    user_data["password"]
                ),
                role=user_data["role"],
            )
        )

    if not users_to_create:
        logger.info("Los usuarios demo ya se encuentran registrados.")
        return

    db.add_all(users_to_create)
    db.commit()

    logger.info(
        "Se registraron %d usuarios demo.",
        len(users_to_create),
    )
