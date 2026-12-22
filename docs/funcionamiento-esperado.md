# Funcionamiento esperado de la aplicación

Este documento describe qué tiene que hacer el sistema y con qué reglas, sin entrar en cómo está programado. Para instalarlo y ejecutarlo, ver el [README principal](../README.md).

Las secciones 1 a 6 describen lo que **funciona hoy**. Lo que está **previsto y todavía no existe** aparece solo en la sección 7.

## 1. Qué problema resuelve

Las vacunas, los reactivos y otros insumos se arruinan si pasan tiempo fuera de su temperatura. Muchas veces nadie lo nota en el momento: una puerta queda mal cerrada, se corta la luz o el equipo empieza a fallar.

El sistema vigila esos equipos de forma continua para:

1. Avisar cuando la temperatura se sale del rango permitido.
2. Dejar registro de qué pasó, cuándo empezó y cuánto duró.
3. Orientar sobre la causa probable.
4. Ayudar a decidir cuándo conviene hacer mantenimiento preventivo.

El sistema informa y registra. No controla los equipos ni decide si un producto sigue siendo apto.

## 2. Quiénes lo usan

| Rol | Para qué lo usa | Qué puede hacer |
|-----|-----------------|-----------------|
| **Operario** (`VIEWER`) | Seguir el estado de los equipos y reaccionar ante un problema | Ver el dashboard, los sensores, los incidentes y el historial; exportar a CSV; calcular el mantenimiento |
| **Administrador** (`ADMIN`) | Además, gestionar los sensores | Todo lo anterior, más activar y desactivar sensores |

Para entrar a la web hay que iniciar sesión. La sesión dura 8 horas. Si alguien sin permiso intenta activar o desactivar un sensor, el sistema lo rechaza y no cambia nada.

## 3. Qué se monitorea

### Equipos

Cada equipo tiene un sensor, un nombre, una ubicación, un tipo y un rango de temperatura permitido. Si no tiene un rango propio, usa el de su tipo:

| Tipo | Rango por defecto |
|------|-------------------|
| Refrigerador | 2 a 8 °C |
| Cámara fría | 8 a 15 °C |
| Ambiente controlado | 15 a 30 °C |

El sistema viene con cinco equipos de ejemplo: dos heladeras, dos cámaras y una sala.

### Lecturas

| Dato | Obligatorio | Uso |
|------|-------------|-----|
| Temperatura (°C) | Sí | Define si la lectura es normal o anómala |
| Humedad (%) | No | Se muestra y se guarda; no genera alertas |
| Puerta abierta o cerrada | No | Se muestra, se guarda y ayuda a estimar la causa de un incidente |

Reglas:

- Cada lectura se guarda con la fecha y hora en que llega al sistema.
- Se rechazan las lecturas de sensores no registrados o desactivados.
- Si falta la humedad o la puerta, la lectura se acepta igual y el dato figura como ausente.

## 4. Reglas de funcionamiento

### Lectura anómala

Una lectura es anómala cuando la temperatura queda por debajo del mínimo o por encima del máximo del equipo. Los valores límite están permitidos: en una heladera de 2 a 8 °C, 8,0 es normal y 8,1 es anómala.

### Alerta

- Se envía un mensaje de Telegram a la **tercera lectura anómala seguida**. Así, un valor suelto no genera un aviso.
- Se envía una sola alerta mientras el problema continúa. Si el equipo se recupera y vuelve a fallar, se avisa de nuevo.
- El mensaje indica el sensor, la temperatura, el rango permitido, la humedad y el estado de la puerta.
- También se avisa cuando se activa o desactiva un sensor.
- Si Telegram no está configurado o no responde, el sistema sigue funcionando y lo deja anotado en su registro.

### Incidente

Un incidente agrupa las lecturas anómalas seguidas de un mismo equipo, para ver un solo problema en lugar de cientos de lecturas.

**Comienzo.** Se abre con la tercera lectura anómala seguida y toma como inicio la primera. Las anomalías sueltas quedan en el historial, pero no forman un incidente.

**Final.** Termina en uno de estos casos:

| Estado final | Cuándo ocurre | Hasta dónde se cuenta la duración |
|--------------|---------------|-----------------------------------|
| Recuperado | Llega una lectura dentro del rango | Esa lectura |
| Sin datos | Pasan más de 30 minutos entre dos lecturas | La última lectura anómala |
| Sensor desactivado | Un administrador desactiva el sensor | La última lectura anómala |

Mientras no termina, figura como **En curso** y su duración llega hasta la última lectura anómala. El cierre por falta de datos se registra cuando el sensor vuelve a enviar: hasta entonces, el incidente sigue figurando en curso.

**Qué registra.** Equipo, inicio, final, duración, cantidad de lecturas, temperatura más alejada del rango, rango vigente en ese momento y causa probable.

**Causa probable.** Se decide al abrir el incidente con la primera regla que se cumple:

| Orden | Causa | Regla |
|-------|-------|-------|
| 1 | Exceso de frío | La temperatura bajó del mínimo |
| 2 | Puerta abierta | La puerta estuvo abierta en los 5 minutos previos o durante las primeras lecturas anómalas |
| 3 | Posible corte de energía | Faltaron datos por más de 10 segundos justo antes |
| 4 | Sin determinar | No hay información sobre la puerta |
| 5 | Posible falla del equipo o del sensor | Ninguna de las anteriores |

Es una orientación para empezar a revisar, no un diagnóstico.

### Estado de conexión

| Estado | Significado |
|--------|-------------|
| En línea | Envió datos en los últimos 10 segundos |
| Fuera de línea | Está activo, pero no envía datos o nunca envió |
| Inactivo | Un administrador lo desactivó |

### Mantenimiento preventivo

El sistema recomienda cada cuántos días conviene detener un equipo para mantenerlo. Compara el costo de una parada planificada con el de una falla imprevista y busca el punto en que el costo diario esperado es menor.

- Usa como historial los días de funcionamiento normal entre un incidente y el siguiente.
- Necesita al menos 5 incidentes por equipo. Con menos, usa valores por defecto y lo indica en pantalla.
- Quien consulta puede cambiar los dos costos y los días mínimo y máximo de la ventana.
- Trata cada incidente como una falla, incluso los causados por una puerta abierta. Por eso el resultado orienta la planificación y no reemplaza las indicaciones del fabricante.

## 5. Qué muestra cada pantalla

| Pantalla | Qué permite responder |
|----------|-----------------------|
| **Dashboard** | ¿Está todo bien ahora? Totales, próximos mantenimientos, gráfico en vivo de un equipo con su rango permitido e incidentes recientes |
| **Sensores** | ¿Cómo está cada equipo? Conexión, última lectura, rango y, para administradores, activar o desactivar |
| **Incidentes** | ¿Qué problemas hubo? Lista filtrable por sensor y por estado (en curso o terminados) |
| **Historial** | ¿Qué midió un equipo en cierto período? Lecturas filtrables por sensor, clasificación y fechas, con exportación a CSV |
| **Mantenimiento** | ¿Cuándo conviene parar este equipo? Ventana recomendada y comparación de costos |

Comportamiento general:

- Las lecturas nuevas aparecen sin recargar la página. Si se corta la conexión, la web lo muestra y reintenta sola.
- El gráfico en vivo conserva las últimas 60 lecturas recibidas desde que se abrió la página.
- Las lecturas fuera de rango se distinguen de las normales por color y por texto.
- Las fechas se muestran en hora de Argentina.
- La exportación a CSV respeta los filtros aplicados.

### Ejemplo completo

1. La puerta de la heladera de vacunas (2 a 8 °C) queda abierta y la temperatura sube a 8,6 °C. El gráfico marca la lectura fuera de rango.
2. A la tercera lectura anómala seguida llega el mensaje de Telegram. Se abre un incidente en curso con causa probable "Puerta abierta".
3. Alguien cierra la puerta y la temperatura vuelve a 7,8 °C. El incidente pasa a "Recuperado", con su duración y la temperatura máxima alcanzada.
4. El incidente queda en la lista y se suma al historial que usa el cálculo de mantenimiento.

## 6. Límites actuales

- **Falta de datos:** un sensor que deja de enviar aparece fuera de línea en la web, pero no genera un aviso.
- **Seguridad:** la web pide iniciar sesión, pero las consultas de lecturas, sensores y estadísticas de la API todavía responden sin sesión. Las cuentas incluidas son de demostración. No está listo para usarse en producción.
- **Carga de prueba:** cualquier usuario con sesión, incluido el operario, puede enviar lecturas de prueba por la API.
- **Equipos:** se cargan desde la configuración inicial. No hay pantalla para crear equipos ni para cambiar su rango o fecha de calibración.
- **Reinicios:** la cuenta de lecturas para Telegram se pierde al reiniciar el sistema. Un incidente en curso puede generar una segunda alerta.
- **Datos de prueba:** las mediciones provienen de un [conjunto de datos público](../data/LICENSES.md) y las fallas las genera el simulador. No hay datos para las cámaras de 8 a 15 °C.

## 7. Previsto, todavía no disponible

| Función | Qué se espera |
|---------|---------------|
| **Aviso de sensor sin datos** | Un mensaje cuando un sensor activo deja de enviar y otro cuando vuelve, sin repetirse |
| **Control de calibración** | Registrar cada calibración y ver si está al día, por vencer, vencida o sin fecha |
| **Reporte por equipo** | Tiempo fuera de rango en un período, temperaturas extremas e incidentes, para auditorías. El tiempo sin datos se informa aparte y no cuenta como correcto |
| **Seguridad para uso real** | Sesión obligatoria en todas las consultas, cuentas propias en lugar de las de demostración y conexión autenticada de los sensores |
| **Base de datos para producción** | PostgreSQL, con las lecturas conservadas al actualizar el sistema |

## 8. Fuera del alcance

- Controlar los equipos a distancia.
- Decidir si una vacuna o un insumo sigue siendo apto.
- Reemplazar los registros o las certificaciones que exija la normativa.
