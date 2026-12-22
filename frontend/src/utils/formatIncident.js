const CAUSE_LABELS = {
  puerta_abierta: "Puerta abierta",
  corte_energia: "Posible corte de energía",
  exceso_frio: "Exceso de frío",
  falla_equipo: "Posible falla del equipo o del sensor",
  sin_determinar: "Sin determinar",
};

const END_LABELS = {
  recuperado: "Recuperado",
  sin_datos: "Sin datos",
  sensor_desactivado: "Sensor desactivado",
};

export function formatCause(cause) {
  return CAUSE_LABELS[cause] ?? CAUSE_LABELS.sin_determinar;
}

export function formatIncidentStatus(incident) {
  if (!incident.ended_at) {
    return "En curso";
  }

  return END_LABELS[incident.end_reason] ?? "Terminado";
}

export function formatDuration(totalSeconds) {
  const seconds = Math.max(0, Math.round(totalSeconds));

  if (seconds < 60) {
    return `${seconds} s`;
  }

  const minutes = Math.floor(seconds / 60);

  if (minutes < 60) {
    const rest = seconds % 60;

    return rest ? `${minutes} min ${rest} s` : `${minutes} min`;
  }

  const hours = Math.floor(minutes / 60);

  if (hours < 24) {
    return `${hours} h ${minutes % 60} min`;
  }

  return `${Math.floor(hours / 24)} d ${hours % 24} h`;
}
