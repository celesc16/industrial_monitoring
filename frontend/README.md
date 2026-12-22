# Frontend — Dashboard de cadena de frío

React + Vite. Se conecta al backend por WebSocket (telemetría en vivo) y
REST (histórico y estadísticas).

## Qué muestra

- **Dashboard:** temperatura, humedad y puerta en vivo del equipo elegido. El
  gráfico de temperatura dibuja el rango permitido del equipo y resalta las
  lecturas que se salen.
- **Sensores:** estado, última lectura y rango de cada equipo.
- **Incidentes:** lecturas seguidas fuera de rango agrupadas, con inicio,
  duración, temperatura extrema y causa probable.
- **Historial:** lecturas con filtros y exportación a CSV.
- **Mantenimiento:** ventana recomendada para cada equipo.

## Estructura

Cada componente vive en su propia carpeta junto con su hoja de estilos
(**CSS Modules**), así el CSS queda aislado por componente y no se
filtra ni colisiona con el de otros. `pages/` arma el layout combinando
componentes.

## 1. Instalar dependencias

```bash
cd frontend
npm install
```

## 2. Configurar variables de entorno

```bash
cp .env_example .env
```

Por defecto apunta a `http://localhost:8000` / `ws://localhost:8000/ws`.
Cambiá esto si tu backend corre en otro host/puerto.

## 3. Levantar en desarrollo

```bash
npm run dev
```

Abrí **http://localhost:5173**. Con el backend corriendo (ver
`backend/README.md`) y el simulador publicando datos, se va a ver la
telemetría entrar en vivo al gráfico.

Si todavía no se tiene Mosquitto/simulador levantado, se puede generar datos
igual pegándole al backend directamente (requiere iniciar sesión):

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@demo.com", "password": "1234"}' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

curl -X POST http://localhost:8000/api/v1/simulate \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"sensor_id": "SENSOR-001", "temperature": 9.4, "humidity": 55, "door_open": true}'
```

## 4. Correr los tests

```bash
npm test
```

## 5. Build de producción

```bash
npm run build
npm run preview  
```
