import { formatTime } from "../../utils/formatDate";

const DOMAIN_PADDING_C = 1;

export function buildChartData(points) {
  return points.map((point, index) => ({
    // Varias lecturas pueden caer en el mismo segundo, así que el eje X
    // usa la posición y no la hora.
    index,
    time: formatTime(point.timestamp),
    temperature: point.temperature,
    humidity: point.humidity ?? null,
    door:
      point.door_open === null || point.door_open === undefined
        ? null
        : Number(point.door_open),
    door_open: point.door_open,
    is_anomaly: Boolean(point.is_anomaly),
  }));
}

/** Agrupa las lecturas anómalas seguidas en una sola banda. */
export function buildAnomalyBands(data) {
  const bands = [];

  data.forEach((item, index) => {
    if (!item.is_anomaly) {
      return;
    }

    const current = bands[bands.length - 1];

    if (current && current.x2 === index - 1) {
      current.x2 = index;
      return;
    }

    bands.push({ x1: Math.max(index - 1, 0), x2: index });
  });

  return bands;
}

/** Dominio del eje Y: siempre deja visible el rango permitido completo. */
export function getTemperatureDomain(data, range) {
  const values = data.map((item) => item.temperature);

  if (range) {
    values.push(range.min, range.max);
  }

  return [
    Math.floor(Math.min(...values) - DOMAIN_PADDING_C),
    Math.ceil(Math.max(...values) + DOMAIN_PADDING_C),
  ];
}

/**
 * Marcas del eje Y: los límites del rango, más los extremos del dominio
 * cuando quedan lo bastante lejos como para no superponer los números.
 */
export function getTemperatureTicks([low, high], range) {
  if (!range) {
    return undefined;
  }

  const minGap = (high - low) * 0.15;
  const ticks = [range.min, range.max];

  if (range.min - low >= minGap) ticks.unshift(low);
  if (high - range.max >= minGap) ticks.push(high);

  return ticks;
}
