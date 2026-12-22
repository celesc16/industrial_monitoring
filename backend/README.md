# Backend — Monitoreo de cadena de frío

API desarrollada con **FastAPI** para monitorear equipos de cadena de frío en tiempo real.

Recibe temperatura, humedad y estado de puerta, guarda las mediciones, detecta temperaturas fuera del rango de cada equipo y las transmite en vivo al dashboard mediante WebSocket.


## Tecnologías

- Python
- FastAPI
- MQTT (Mosquitto)
- WebSocket
- SQLite por defecto (configurable con `DATABASE_URL`)
- Docker

## 1. Instalar dependencias

```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Configurar variables de entorno

```bash
cp .env_example .env
```

Para las alertas de Telegram: crear un bot con `@BotFather`, copiar el token,
y obtener tu `chat_id` hablándole a `@userinfobot`. Si dejás esos campos
vacíos, el sistema funciona igual: solo queda logueado como warning en vez
de mandar el mensaje.

## 3. Levantar el broker MQTT (Mosquitto)

```bash
docker compose up -d mosquitto
```

> `allow_anonymous true` en `mosquitto.conf` es solo para desarrollo.
> Para producción, configurar usuario/contraseña o certificados.

## 4. Levantar el backend

```bash
uvicorn app.main:app --reload --port 8000
```

(o `docker compose up --build` para levantar backend + Mosquitto juntos)

- WebSocket en vivo: `ws://localhost:8000/ws?token=<token>`
- Histórico: `GET http://localhost:8000/api/v1/readings?page=1&page_size=20`
- Estadísticas: `GET http://localhost:8000/api/v1/stats`
- Salud: `GET http://localhost:8000/api/v1/health`
- Docs interactivas (Swagger): `http://localhost:8000/docs`

### Variables de lectura y equipos

Cada lectura de cadena de frío lleva:

| Campo         | Tipo   | Obligatorio | Descripción                          |
|---------------|--------|-------------|--------------------------------------|
| `sensor_id`   | string | sí          | Identificador del equipo monitoreado |
| `temperature` | float  | sí          | Temperatura en °C                    |
| `humidity`    | float  | no          | Humedad relativa en %                |
| `door_open`   | bool   | no          | Puerta abierta                       |

Cada equipo tiene un `equipment_type` con su rango por defecto:

| `equipment_type`    | Rango (°C) |
|---------------------|------------|
| `refrigerador`      | 2 a 8      |
| `camara_fria`        | 8 a 15     |
| `ambiente_controlado`| 15 a 30    |

El rango se puede ajustar por equipo con `min_temp`/`max_temp`, y
`calibrated_at` registra la fecha de la última calibración del sensor.
Una lectura se marca como anomalía cuando la temperatura queda fuera del
rango del equipo.

### Incidentes

Un incidente agrupa las lecturas anómalas seguidas de un equipo. Se abre con
la tercera, igual que la alerta de Telegram, y toma como inicio la primera.
Termina con la primera lectura dentro del rango (`recuperado`), si el sensor
se desactiva (`sensor_desactivado`) o si pasan más de
`INCIDENT_MAX_GAP_SECONDS` sin datos (`sin_datos`, 1800 por defecto). En estos
dos últimos casos la duración llega hasta la última lectura anómala.

`GET /api/v1/incidents` los lista (requiere token) y acepta `sensor_id`,
`is_open`, `page` y `page_size`.

La causa probable sale de reglas simples, evaluadas en este orden al abrirse
el incidente. Es una orientación, no un diagnóstico:

| `probable_cause` | Regla                                                        |
|------------------|--------------------------------------------------------------|
| `exceso_frio`    | La temperatura bajó del mínimo                               |
| `puerta_abierta` | La puerta estuvo abierta en los 5 minutos previos o al subir |
| `corte_energia`  | Faltaron datos por más de `SENSOR_OFFLINE_SECONDS`           |
| `sin_determinar` | El sensor no informa el estado de la puerta                  |
| `falla_equipo`   | Ninguna de las anteriores: equipo de frío o sensor           |

La tabla `incidents` se crea sola al arrancar el backend. Si la base ya tenía
lecturas, los incidentes anteriores se arman en ese primer arranque, sin
modificar las lecturas.

### Autenticación y roles (RBAC)

Al iniciar la app se crean automáticamente dos cuentas demo si no existen:

| Rol      | Email               | Contraseña | Permisos                                                  |
|----------|---------------------|------------|-----------------------------------------------------------|
| ADMIN    | `admin@demo.com`    | `1234`     | Consultas + activar/desactivar sensores (controles demo)  |
| VIEWER   | `operario@demo.com` | `1234`     | Consultas (solo lectura)                                  |

Obtener un token JWT:

```bash
curl -X POST http://localhost:8000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@demo.com", "password": "1234"}'
```

Devuelve `access_token`, `role` y `email`. Incluí el token en el header
`Authorization: Bearer <token>` para acceder a rutas protegidas, por
ejemplo `PATCH /api/v1/sensors/{id}/status` (solo ADMIN).

- Sin token → `401`.
- Token de un rol `VIEWER` en ruta de administrador → `403`.
- Token inválido o expirado → `401`.

### Planificación de mantenimiento (programación matemática / confiabilidad)

El dominio `maintenance_scheduler` recomienda la edad óptima a la que
conviene detener preventivamente un equipo, minimizando el costo
esperado por día de operación, combinando dos términos que penalizan el
retraso del mantenimiento:

- Se modela el tiempo hasta la falla con una **distribución de Weibull**:
  fiabilidad `R(t) = e^{-(t/η)^β}` y probabilidad de falla acumulada
  `F(t) = 1 - R(t)`. El shape `β > 1` refleja fallas por desgaste.
- La decisión `T` es la **edad de reemplazo preventivo** (ventana en días).
- Si el equipo llega a `T` sin fallar: parada planificada de costo `C_m`.
- Si falla antes de `T`: parada no planificada de costo `C_f >> C_m`.

Minimizamos la tasa de costo esperado por día (modelo de reemplazo por
edad de Barlow-Proschan):

```
C(T) = [ C_m·R(T) + C_f·F(T) ] / ∫₀ᵀ R(t) dt
```

El numerador es el costo esperado del ciclo y el denominador, su
duración esperada. Retrasar `T` aumenta `F(T)`, trasladando cada vez más
paradas al escenario caro de falla no planificada (`C_f` en vez de
`C_m`); apurarlo demasiado paga `C_m` con una frecuencia innecesaria.
El óptimo equilibra ambos, y el modelo reporta además el costo de "dejarlo
correr hasta fallar" (`C_f` dividido por el MTTF) para dimensionar el
ahorro de mantener antes de ese punto.

La forma y escala de Weibull `(β, η)` se estiman por momentos (CV ↔ β,
η = media / Γ(1 + 1/β)) a partir del historial del sensor: los días
de funcionamiento normal entre el final de un incidente y el comienzo del
siguiente. Si el historial es escaso se
usan parámetros por defecto y se reporta `parameters_estimated=false`.

Endpoint (recibe `sensor_id` en el path; los costos son opcionales):

```bash
curl -X POST http://localhost:8000/api/v1/maintenance/sensors/SENSOR-001/schedule \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"preventive_cost": 1000, "failure_cost": 20000, "min_window_days": 0.5, "max_window_days": 365}'
```

Respuesta: `recommended_window_days` (ventana óptima), costos esperados por
día (planificado / no planificado / total), la probabilidad de falla en esa
ventana, los parámetros Weibull usados y el `config_used`.

El cálculo vive en `app/domains/maintenance_scheduler/service.py`
(lógica pura, sin dependencias de FastAPI), los datos se leen a través de
`MaintenanceRepository`, y el endpoint solo mapea excepciones de dominio a
HTTP.

## 5. Probar de punta a punta

**Opción A — con el simulador real (MQTT):**

```bash
cd ../simulator
pip install -r requirements.txt
python replay_simulator.py --csv 2nd_experiment.csv --speed x10
```

El replay publica lecturas de cadena de frío (`temperature`, `humidity` y
`door_open`) en el tópico `sensores/<id>/datos` y permite inyectar escenarios
de falla (puerta abierta, corte de energía, deriva de calibración, deshielo).
Ver `simulator/README.md`.

**Opción B — sin Mosquitto, solo para probar el backend (requiere token):**

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@demo.com", "password": "1234"}' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

curl -X POST http://localhost:8000/api/v1/simulate \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"sensor_id": "SENSOR-001", "temperature": 12.5, "humidity": 55, "door_open": true}'
```

## 6. Correr los tests

```bash
pytest
```
