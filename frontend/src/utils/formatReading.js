const RANGE_FORMATTER = new Intl.NumberFormat("es-AR", {
  maximumFractionDigits: 1,
});

export function formatDoor(doorOpen) {
  if (doorOpen === null || doorOpen === undefined) {
    return "—";
  }

  return doorOpen ? "Abierta" : "Cerrada";
}

export function getTempRange(sensor) {
  const min = sensor?.min_temp;
  const max = sensor?.max_temp;

  if (!Number.isFinite(min) || !Number.isFinite(max)) {
    return null;
  }

  return { min, max };
}

export function formatTempRange(range) {
  if (!range) {
    return "—";
  }

  return `${RANGE_FORMATTER.format(range.min)} a ${RANGE_FORMATTER.format(range.max)} °C`;
}
