# Industrial Monitoring — Cadena de frío

[![Tests](https://github.com/celesc16/industrial_monitoring/actions/workflows/tests.yml/badge.svg?branch=develop)](https://github.com/celesc16/industrial_monitoring/actions/workflows/tests.yml?query=branch%3Adevelop)

Sistema de monitoreo en tiempo real para equipos de cadena de frío (heladeras de vacunas, cámaras y salas climatizadas). Recibe temperatura, humedad y estado de la puerta por MQTT, detecta cuándo un equipo se sale de su rango permitido, avisa por Telegram y muestra todo en un dashboard web.

---

## Arquitectura

```
simulator ──MQTT──> Mosquitto ──> backend ──WebSocket / REST──> frontend
                                     │
                                     ├── base de datos
                                     └── alertas de Telegram
```

### Backend

- Recibe las lecturas por MQTT y las guarda.
- Marca como anomalía toda temperatura fuera del rango del equipo.
- Envía una alerta de Telegram después de 3 lecturas anómalas seguidas.
- Agrupa esas lecturas en un incidente, con inicio, duración y causa probable.
- Expone históricos, estadísticas y planificación de mantenimiento por REST, y las lecturas en vivo por WebSocket.

Ver [`backend/README.md`](backend/README.md).

### Frontend

- Temperatura, humedad y puerta en vivo, con el rango permitido de cada equipo dibujado en el gráfico.
- Estado de los equipos, historial con filtros y exportación a CSV.
- Incidentes por equipo, en curso y terminados.
- Planificador de mantenimiento.

Ver [`frontend/README.md`](frontend/README.md).

### Simulator

- Reproduce mediciones reales de una heladera y las publica por MQTT.
- Permite provocar fallas: puerta abierta, corte de energía, deriva de calibración y deshielo.

Ver [`simulator/README.md`](simulator/README.md).

---

## Tecnologías

- **Backend:** Python, FastAPI, SQLAlchemy, MQTT (Mosquitto), Docker
- **Frontend:** React, Vite, Recharts, CSS Modules
- **Base de datos:** SQLite por defecto o PostgreSQL, según `DATABASE_URL`, con migraciones de Alembic

---

## Ejecución completa

Requisitos: Python 3.10+, Node.js con npm y Docker (para Mosquitto).

Cada módulo tiene su instalación en su propio README. Con las dependencias instaladas, abrí una terminal por paso:

1. Broker MQTT y backend:

```bash
cd backend
docker compose up -d mosquitto
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

2. Simulador:

```bash
cd simulator
python replay_simulator.py --speed x10
```

3. Frontend, en http://localhost:5173:

```bash
cd frontend
npm run dev
```

---

## Tests

Cada módulo explica cómo correr sus tests en su README. GitHub Actions los corre todos, junto con el build del frontend, en cada push y pull request.

---

## Estado del proyecto

Funciona hoy: telemetría en vivo, rangos por equipo, alertas de Telegram, incidentes, historial, roles de usuario, planificador de mantenimiento y simulación de fallas.

Qué tiene que hacer la aplicación, con sus reglas, sus límites y lo que está previsto: [`docs/funcionamiento-esperado.md`](docs/funcionamiento-esperado.md).

---

## Datos y licencia

Los CSV de `data/` provienen del *Cold Chain Monitoring Dataset* (CC BY 4.0). La atribución está en [`data/LICENSES.md`](data/LICENSES.md).

El código está bajo la licencia MIT.
