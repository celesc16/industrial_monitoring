"""Replay de series de cadena de frío por MQTT con inyección de escenarios.

Reproduce un CSV de ``data/`` publicando lecturas en el tópico
``sensores/<id>/datos`` (el mismo que consume el backend), con velocidad
configurable, y permite inyectar escenarios de falla con nombre que se
aplican como transformaciones sobre la serie normal (no leídos del CSV).

Uso:
    python replay_simulator.py --speed x10 --csv 2nd_experiment.csv
    python replay_simulator.py --speed x60 --csv 2nd_experiment.csv --dry-run

Controles de consola (mientras corre):
    lista                 -> muestra los escenarios disponibles
    <escenario> <id>      -> activa un escenario sobre un sensor
    q                     -> sale

Solo depende de ``paho-mqtt`` y de la librería estándar.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuración de los escenarios (duración y magnitud)
# ---------------------------------------------------------------------------
PUERTA_ABIERTA_DURATION_S = 30.0
PUERTA_ABIERTA_MAGNITUDE_C = 6.0

CORTE_ENERGIA_DURATION_S = 20.0

DERIVA_CALIBRACION_DURATION_S = 120.0
DERIVA_CALIBRACION_RATE_C_PER_S = 0.05

DESHIELO_ANOMALO_DURATION_S = 120.0
DESHIELO_ANOMALO_PERIOD_S = 15.0
DESHIELO_ANOMALO_SPIKE_DURATION_S = 4.0
DESHIELO_ANOMALO_MAGNITUDE_C = 5.0

DEFAULT_CSV = "2nd_experiment.csv"
DEFAULT_SENSOR_ID = "SENSOR-001"
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

DEFAULT_BROKER = os.getenv("MQTT_BROKER", "localhost")
DEFAULT_PORT = int(os.getenv("MQTT_PORT", "1883"))

# Por defecto, los de desarrollo de backend/docker-compose.yml.
MQTT_USERNAME = os.getenv("MQTT_USERNAME", "monitoreo")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "monitoreo")
CONNECT_TIMEOUT_S = 10.0


# ---------------------------------------------------------------------------
# Escenarios: funciones puras (testeables sin broker)
# ---------------------------------------------------------------------------
def puerta_abierta(
    base_temperature: float,
    elapsed_s: float,
    *,
    duration_s: float = PUERTA_ABIERTA_DURATION_S,
    magnitude_c: float = PUERTA_ABIERTA_MAGNITUDE_C,
) -> float | None:
    """Temperatura que sube de forma gradual y luego se recupera.

    La subida sigue media onda de seno: arranca y termina en la
    temperatura base, y alcanza el pico a mitad de la duración.
    """
    if duration_s <= 0 or elapsed_s <= 0 or elapsed_s >= duration_s:
        return base_temperature

    progress = elapsed_s / duration_s

    return base_temperature + magnitude_c * math.sin(math.pi * progress)


def corte_energia(
    base_temperature: float,
    elapsed_s: float,
    *,
    duration_s: float = CORTE_ENERGIA_DURATION_S,
) -> float | None:
    """Corta la publicación durante ``duration_s`` y luego la reanuda.

    Devuelve ``None`` mientras el sensor está caído (no se publica nada)
    y la temperatura base una vez que vuelve la energía.
    """
    if elapsed_s < duration_s:
        return None

    return base_temperature


def deriva_calibracion(
    base_temperature: float,
    elapsed_s: float,
    *,
    rate_c_per_s: float = DERIVA_CALIBRACION_RATE_C_PER_S,
) -> float | None:
    """Suma un desvío que crece linealmente con el paso del tiempo."""
    if elapsed_s <= 0:
        return base_temperature

    return base_temperature + rate_c_per_s * elapsed_s


def deshielo_anomalo(
    base_temperature: float,
    elapsed_s: float,
    *,
    period_s: float = DESHIELO_ANOMALO_PERIOD_S,
    spike_duration_s: float = DESHIELO_ANOMALO_SPIKE_DURATION_S,
    magnitude_c: float = DESHIELO_ANOMALO_MAGNITUDE_C,
) -> float | None:
    """Picos periódicos de temperatura con un patrón fuera de lo normal.

    Dentro de cada período, los primeros ``spike_duration_s`` segundos
    presentan un pico que decae hasta volver a la temperatura base.
    """
    if elapsed_s <= 0 or period_s <= 0 or spike_duration_s <= 0:
        return base_temperature

    phase = elapsed_s % period_s

    if phase >= spike_duration_s:
        return base_temperature

    decay = 1.0 - (phase / spike_duration_s)

    return base_temperature + magnitude_c * decay


SCENARIO_FUNCTIONS = {
    "puerta_abierta": puerta_abierta,
    "corte_energia": corte_energia,
    "deriva_calibracion": deriva_calibracion,
    "deshielo_anomalo": deshielo_anomalo,
}

SCENARIO_DURATIONS_S = {
    "puerta_abierta": PUERTA_ABIERTA_DURATION_S,
    "corte_energia": CORTE_ENERGIA_DURATION_S,
    "deriva_calibracion": DERIVA_CALIBRACION_DURATION_S,
    "deshielo_anomalo": DESHIELO_ANOMALO_DURATION_S,
}

SCENARIO_DESCRIPTIONS = {
    "puerta_abierta": "se abre la puerta, la temperatura sube y luego se recupera",
    "corte_energia": "el sensor deja de publicar y luego reanuda",
    "deriva_calibracion": "desvío que crece lentamente en el tiempo",
    "deshielo_anomalo": "picos periódicos de temperatura anómalos",
}


def apply_scenario(
    name: str,
    base_temperature: float,
    elapsed_s: float,
) -> float | None:
    """Aplica un escenario por nombre sobre una temperatura base.

    Devuelve la temperatura transformada, o ``None`` si la lectura debe
    suprimirse (por ejemplo durante un corte de energía).
    """
    function = SCENARIO_FUNCTIONS.get(name)

    if function is None:
        raise ValueError(f"Escenario desconocido: {name}")

    return function(base_temperature, elapsed_s)


def is_door_open(
    scenario: str | None,
    elapsed_s: float = 0.0,
    *,
    duration_s: float = PUERTA_ABIERTA_DURATION_S,
) -> bool:
    """Estado de la puerta que corresponde al escenario activo.

    En ``puerta_abierta`` la puerta queda abierta mientras la temperatura
    sube (primera mitad) y se cierra en el pico, cuando empieza a
    recuperarse. En cualquier otro caso está cerrada.
    """
    return (
        scenario == "puerta_abierta"
        and 0 <= elapsed_s < duration_s / 2
    )


# ---------------------------------------------------------------------------
# Payload compatible con backend/app/schemas/reading.py (SensorReadingIn)
# ---------------------------------------------------------------------------
def build_payload(
    sensor_id: str,
    temperature: float,
    humidity: float | None = None,
    door_open: bool = False,
) -> dict:
    """Construye el payload con las mismas claves que ``SensorReadingIn``."""
    return {
        "sensor_id": sensor_id,
        "temperature": round(float(temperature), 2),
        "humidity": (
            round(float(humidity), 2)
            if humidity is not None
            else None
        ),
        "door_open": door_open,
    }


# ---------------------------------------------------------------------------
# Lectura y normalización de los CSV
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SeriesPoint:
    timestamp_s: float
    temperature: float
    humidity: float | None


def _is_number(value: str) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def detect_csv_layout(rows: list[list[str]]) -> tuple[bool, int, int, int | None]:
    """Detecta header e índices de (tiempo, temperatura, humedad).

    No asume nombres de columnas: si hay header busca por coincidencias de
    nombre; si no lo hay, usa las posiciones típicas ``0, 1, 2``.
    """
    if not rows:
        raise ValueError("El CSV está vacío.")

    first_row = rows[0]
    has_header = not all(_is_number(cell) for cell in first_row)

    if not has_header:
        humidity_index = 2 if len(first_row) > 2 else None
        return False, 0, 1, humidity_index

    names = [cell.strip().lower() for cell in first_row]

    def find(*needles: str) -> int | None:
        for index, name in enumerate(names):
            if any(needle in name for needle in needles):
                return index
        return None

    time_index = find("timestamp", "time", "tiempo", "hora", "fecha")
    temperature_index = find("temperature", "temp", "temperatura")
    humidity_index = find("humidity", "hum", "humedad")

    if time_index is None:
        time_index = 0

    if temperature_index is None:
        temperature_index = next(
            (
                index
                for index in range(len(first_row))
                if index != time_index
            ),
            None,
        )

    return True, time_index, temperature_index, humidity_index


def _detect_timestamp_unit(raw_timestamps: list[float]) -> float:
    """Devuelve 1000.0 si parece estar en ms, o 1.0 si ya está en segundos."""
    if len(raw_timestamps) < 2:
        return 1.0

    deltas = [
        right - left
        for left, right in zip(raw_timestamps, raw_timestamps[1:])
        if right > left
    ]

    if not deltas:
        return 1.0

    deltas.sort()
    median_delta = deltas[len(deltas) // 2]

    return 1000.0 if median_delta >= 1000 else 1.0


def read_csv_series(path: str | Path) -> list[SeriesPoint]:
    """Lee un CSV y devuelve la serie con el tiempo relativo en segundos."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = [
            row
            for row in csv.reader(handle)
            if row and any(cell.strip() for cell in row)
        ]

    has_header, time_index, temperature_index, humidity_index = (
        detect_csv_layout(rows)
    )

    data_rows = rows[1:] if has_header else rows

    raw: list[tuple[float, float, float | None]] = []

    for row in data_rows:
        if temperature_index >= len(row):
            continue

        try:
            timestamp = float(row[time_index])
            temperature = float(row[temperature_index])
        except (ValueError, IndexError):
            continue

        humidity = None

        if humidity_index is not None and humidity_index < len(row):
            try:
                humidity = float(row[humidity_index])
            except ValueError:
                humidity = None

        raw.append((timestamp, temperature, humidity))

    if not raw:
        raise ValueError(f"El CSV '{path}' no contiene lecturas válidas.")

    unit = _detect_timestamp_unit([timestamp for timestamp, _, _ in raw])
    start = raw[0][0] / unit

    return [
        SeriesPoint(
            timestamp_s=(timestamp / unit) - start,
            temperature=temperature,
            humidity=humidity,
        )
        for timestamp, temperature, humidity in raw
    ]


def describe_series(points: list[SeriesPoint]) -> str:
    temperatures = [point.temperature for point in points]

    return (
        f"{len(points)} lecturas | "
        f"duración {points[-1].timestamp_s:.0f}s | "
        f"temperatura {min(temperatures):.1f}-{max(temperatures):.1f} °C"
    )


# ---------------------------------------------------------------------------
# Estado de escenarios activos por sensor
# ---------------------------------------------------------------------------
@dataclass
class ScenarioState:
    name: str
    start_elapsed_s: float


class ReplayClock:
    """Reloj compartido con el hilo de consola (tiempo de la serie)."""

    def __init__(self) -> None:
        self._value = 0.0
        self._lock = threading.Lock()

    def set(self, value: float) -> None:
        with self._lock:
            self._value = value

    def now(self) -> float:
        with self._lock:
            return self._value


def resolve_sensor_temperature(
    point: SeriesPoint,
    state: ScenarioState | None,
) -> float | None:
    """Temperatura efectiva a publicar, aplicando el escenario si hay uno.

    ``None`` significa que la lectura se suprime (corte de energía).
    """
    if state is None:
        return point.temperature

    elapsed = point.timestamp_s - state.start_elapsed_s

    return apply_scenario(state.name, point.temperature, elapsed)


def resolve_door_open(
    point: SeriesPoint,
    state: ScenarioState | None,
) -> bool:
    """Estado de puerta a publicar. Los CSV no lo traen: sale del escenario."""
    if state is None:
        return False

    return is_door_open(
        state.name,
        point.timestamp_s - state.start_elapsed_s,
    )


# ---------------------------------------------------------------------------
# MQTT
# ---------------------------------------------------------------------------
def build_topic(sensor_id: str) -> str:
    return f"sensores/{sensor_id}/datos"


def connect_mqtt(broker: str, port: int):
    import paho.mqtt.client as mqtt

    answered = threading.Event()
    result = {}

    def on_connect(client, userdata, flags, reason_code, properties=None):
        result["reason"] = reason_code
        answered.set()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
    client.on_connect = on_connect
    client.connect(broker, port, keepalive=60)
    client.loop_start()

    # El broker responde después de connect(): sin esperar, un usuario
    # rechazado pasaría inadvertido y las lecturas se perderían.
    if not answered.wait(CONNECT_TIMEOUT_S):
        client.loop_stop()
        raise ConnectionError("el broker no respondió")

    if result["reason"].is_failure:
        client.disconnect()
        client.loop_stop()
        raise ConnectionError(
            f"conexión rechazada ({result['reason']}). "
            "Revisá MQTT_USERNAME y MQTT_PASSWORD"
        )

    return client


# ---------------------------------------------------------------------------
# Bucle de reproducción
# ---------------------------------------------------------------------------
def replay(
    points: list[SeriesPoint],
    sensors: list[str],
    speed: float,
    client=None,
    stop_event: threading.Event | None = None,
) -> None:
    stop_event = stop_event or threading.Event()
    clock = ReplayClock()
    scenarios: dict[str, ScenarioState] = {}

    console = threading.Thread(
        target=console_loop,
        args=(scenarios, clock, stop_event, sensors),
        daemon=True,
    )
    console.start()

    try:
        for index, point in enumerate(points):
            if stop_event.is_set():
                break

            clock.set(point.timestamp_s)

            for sensor_id in sensors:
                state = scenarios.get(sensor_id)

                if state is not None:
                    elapsed = point.timestamp_s - state.start_elapsed_s

                    if elapsed > SCENARIO_DURATIONS_S[state.name]:
                        del scenarios[sensor_id]
                        state = None

                temperature = resolve_sensor_temperature(point, state)

                if temperature is None:
                    continue

                payload = build_payload(
                    sensor_id,
                    temperature,
                    point.humidity,
                    resolve_door_open(point, state),
                )

                publish(client, sensor_id, payload)

            if index + 1 < len(points):
                delta = points[index + 1].timestamp_s - point.timestamp_s
                time.sleep(max(delta, 0.0) / speed)

    except KeyboardInterrupt:
        print("\nDeteniendo replay...")

    finally:
        stop_event.set()


def format_door(door_open: bool) -> str:
    return "abierta" if door_open else "cerrada"


def publish(client, sensor_id: str, payload: dict) -> None:
    if client is None:
        print(
            f"[dry-run] {build_topic(sensor_id)} -> "
            f"temp={payload['temperature']} °C | "
            f"hum={payload['humidity']} | "
            f"puerta={format_door(payload['door_open'])}"
        )
        return

    topic = build_topic(sensor_id)
    result = client.publish(topic, json.dumps(payload))

    if result.rc != 0:
        print(f"❌ No se pudo publicar en {topic}. Código: {result.rc}")
        return

    print(
        f"[{sensor_id}] "
        f"temp={payload['temperature']} °C | "
        f"hum={payload['humidity']} | "
        f"puerta={format_door(payload['door_open'])}"
    )


# ---------------------------------------------------------------------------
# Consola
# ---------------------------------------------------------------------------
def print_help(sensors: list[str]) -> None:
    print()
    print("Controles de consola:")
    print("  lista                 -> ver escenarios disponibles")
    print("  <escenario> <id>      -> activar escenario en un sensor")
    print("  q                     -> salir")
    print(f"Sensores: {', '.join(sensors)}")
    print()


def print_scenarios() -> None:
    print()
    print("Escenarios disponibles:")

    for name, description in SCENARIO_DESCRIPTIONS.items():
        print(f"  {name:<20} {description}")

    print()


def handle_command(
    command: str,
    sensors: list[str],
    scenarios: dict[str, ScenarioState],
    clock: ReplayClock,
) -> bool:
    """Procesa una línea de consola. Devuelve True si hay que salir."""
    text = command.strip()

    if not text:
        return False

    lowered = text.lower()

    if lowered in {"q", "quit", "exit", "salir"}:
        return True

    if lowered in {"lista", "list", "ayuda", "help", "?"}:
        print_scenarios()
        return False

    parts = text.split()
    name = parts[0].lower()
    sensor_id = parts[1] if len(parts) > 1 else sensors[0]

    if name not in SCENARIO_FUNCTIONS:
        print(f"Escenario desconocido: '{name}'. Usá 'lista' para verlos.")
        return False

    if sensor_id not in sensors:
        print(
            f"El sensor '{sensor_id}' no está en la lista. "
            f"Usá uno de: {', '.join(sensors)}"
        )
        return False

    scenarios[sensor_id] = ScenarioState(
        name=name,
        start_elapsed_s=clock.now(),
    )

    print(
        f"▶ Escenario '{name}' activado en {sensor_id} "
        f"({SCENARIO_DESCRIPTIONS[name]})."
    )

    return False


def console_loop(
    scenarios: dict[str, ScenarioState],
    clock: ReplayClock,
    stop_event: threading.Event,
    sensors: list[str],
) -> None:
    print_help(sensors)

    while not stop_event.is_set():
        try:
            command = input("> ")
        except EOFError:
            # Sin consola interactiva (stdin cerrado): el replay sigue solo.
            return

        if handle_command(command, sensors, scenarios, clock):
            stop_event.set()
            return


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def parse_speed(value: str) -> float:
    text = str(value).strip().lower()

    if text.startswith("x"):
        text = text[1:]

    try:
        speed = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Velocidad inválida: '{value}'. Usá x1, x10 o x60."
        )

    if speed <= 0:
        raise argparse.ArgumentTypeError("La velocidad debe ser mayor a 0.")

    return speed


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Reproduce un CSV de cadena de frío por MQTT y permite "
            "inyectar escenarios de falla."
        )
    )
    parser.add_argument(
        "--csv",
        default=DEFAULT_CSV,
        help=f"Nombre o ruta del CSV (default: {DEFAULT_CSV}).",
    )
    parser.add_argument(
        "--data-dir",
        default=str(DEFAULT_DATA_DIR),
        help="Directorio donde buscar el CSV.",
    )
    parser.add_argument(
        "--speed",
        type=parse_speed,
        default=parse_speed("x1"),
        help="Velocidad de reproducción: x1, x10, x60.",
    )
    parser.add_argument(
        "--sensors",
        default=DEFAULT_SENSOR_ID,
        help="IDs de sensor separados por coma.",
    )
    parser.add_argument("--broker", default=DEFAULT_BROKER)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="No se conecta al broker; imprime los payloads.",
    )

    return parser.parse_args(argv)


def resolve_csv_path(csv_arg: str, data_dir: str) -> Path:
    candidate = Path(csv_arg)

    if candidate.is_file():
        return candidate

    return Path(data_dir) / csv_arg


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)

    csv_path = resolve_csv_path(args.csv, args.data_dir)

    if not csv_path.is_file():
        print(f"❌ No se encontró el CSV: {csv_path}")
        return

    points = read_csv_series(csv_path)
    sensors = [item.strip() for item in args.sensors.split(",") if item.strip()]

    print(f"📄 CSV: {csv_path} ({describe_series(points)})")
    print(f"⚡ Velocidad: x{args.speed:g}")
    print(f"📡 Sensores: {', '.join(sensors)}")

    client = None

    if args.dry_run:
        print("🧪 Modo dry-run: no se conecta al broker.")
    else:
        try:
            client = connect_mqtt(args.broker, args.port)
        except OSError as exc:
            print(
                f"❌ No se pudo conectar al broker MQTT "
                f"{args.broker}:{args.port}: {exc}"
            )
            return

        print(f"📡 Broker MQTT: {args.broker}:{args.port}")

    replay(points, sensors, args.speed, client=client)

    if client is not None:
        client.loop_stop()
        client.disconnect()

    print("Replay finalizado.")


if __name__ == "__main__":
    main()
