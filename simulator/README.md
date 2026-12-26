# Simulador — Cadena de frío

`replay_simulator.py` reproduce un CSV de `data/` y publica cada lectura en el tópico `sensores/<id>/datos`, el mismo que consume el backend.

## Uso

```bash
cd simulator
pip install -r requirements.txt
python replay_simulator.py --speed x10
```

Sin broker, para ver las lecturas en la consola:

```bash
python replay_simulator.py --speed x10 --dry-run
```

| Opción      | Valor por defecto    | Descripción                              |
|-------------|----------------------|------------------------------------------|
| `--csv`     | `2nd_experiment.csv` | Archivo de `data/` o ruta a un CSV       |
| `--speed`   | `x1`                 | Velocidad: `x1`, `x10`, `x60`            |
| `--sensors` | `SENSOR-001`         | IDs separados por coma                   |
| `--broker`  | `localhost`          | Broker MQTT (o variable `MQTT_BROKER`)   |
| `--port`    | `1883`               | Puerto MQTT (o variable `MQTT_PORT`)     |
| `--dry-run` | —                    | Imprime las lecturas sin conectarse      |

El usuario y la contraseña del broker se toman de las variables `MQTT_USERNAME` y `MQTT_PASSWORD`. Por defecto son los de desarrollo (`monitoreo`); si los cambiaste en `backend/.env`, indicá los mismos:

```bash
MQTT_USERNAME=usuario MQTT_PASSWORD=clave python replay_simulator.py --speed x10
```

## Qué CSV usar con cada equipo

Todos los sensores de `--sensors` reciben la misma serie, así que conviene elegir equipos cuyo rango corresponda a los datos:

| CSV                  | Temperatura    | Equipos                                   |
|----------------------|----------------|-------------------------------------------|
| `2nd_experiment.csv` | 4,3 a 10,5 °C  | `SENSOR-001`, `SENSOR-003` (2 a 8 °C)     |
| `normal.csv`         | 21,6 a 22,2 °C | `SENSOR-005` (15 a 30 °C)                 |
| `open_door.csv`      | 20,5 a 25,4 °C | `SENSOR-005` (15 a 30 °C)                 |

`2nd_experiment.csv` supera los 8 °C en algunos tramos, por lo que genera anomalías aunque no se active ningún escenario. No hay datos para las cámaras de 8 a 15 °C (`SENSOR-002` y `SENSOR-004`).

## Lectura publicada

```json
{"sensor_id": "SENSOR-001", "temperature": 7.5, "humidity": 47.0, "door_open": false}
```

Los CSV no incluyen el estado de la puerta: `door_open` lo define el escenario activo.

## Escenarios de falla

Mientras corre, escribí `<escenario> <id>` y Enter. `lista` los muestra y `q` sale.

| Escenario            | Duración | Efecto                                                               |
|----------------------|----------|----------------------------------------------------------------------|
| `puerta_abierta`     | 30 s     | Puerta abierta 15 s mientras sube la temperatura; se cierra y baja   |
| `corte_energia`      | 20 s     | El sensor deja de publicar                                           |
| `deriva_calibracion` | 120 s    | Desvío que crece lentamente                                          |
| `deshielo_anomalo`   | 120 s    | Picos periódicos de temperatura                                      |

La duración se mide en tiempo de la serie: con `--speed x10`, 30 s pasan en 3 s reales.

## Tests

```bash
pytest
```

## Simulador anterior

`legacy/sensor_simulator.py` es el simulador de máquinas industriales (vibración y presión). Se conserva solo como referencia y no debe usarse con el backend actual.
