import { formatDateTime } from "../../utils/formatDate";
import {
  formatCause,
  formatDuration,
  formatIncidentStatus,
} from "../../utils/formatIncident";
import { formatNumber } from "../../utils/formatNumber";
import styles from "./IncidentsTable.module.css";

function statusClass(incident) {
  if (!incident.ended_at) {
    return styles.openBadge;
  }

  return incident.end_reason === "recuperado"
    ? styles.recoveredBadge
    : styles.neutralBadge;
}

export default function IncidentsTable({
  incidents = [],
  loading = false,
  emptyMessage = "No se encontraron incidentes.",
}) {
  if (loading || incidents.length === 0) {
    return (
      <div className="panel">
        <div className="empty-state">
          {loading ? "Cargando incidentes…" : emptyMessage}
        </div>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className={styles.tableWrap}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th>Inicio</th>
              <th>Equipo</th>
              <th>Duración</th>
              <th>Temperatura extrema</th>
              <th>Causa probable</th>
              <th>Lecturas</th>
              <th>Estado</th>
            </tr>
          </thead>

          <tbody>
            {incidents.map((incident) => (
              <tr key={incident.id}>
                <td className={`mono ${styles.nowrap}`}>
                  {formatDateTime(incident.started_at)}
                </td>

                <td>
                  {incident.sensor_name}
                  <small className={styles.secondary}>
                    {incident.sensor_id}
                  </small>
                </td>

                <td className={`mono ${styles.nowrap}`}>
                  {formatDuration(incident.duration_seconds)}
                </td>

                <td className="mono">
                  {formatNumber(incident.peak_temperature)} °C
                  <small className={styles.secondary}>
                    permitido {incident.min_temp} a{" "}
                    {incident.max_temp} °C
                  </small>
                </td>

                <td>{formatCause(incident.probable_cause)}</td>

                <td className="mono">{incident.readings_count}</td>

                <td>
                  <span
                    className={`${styles.badge} ${statusClass(incident)}`}
                  >
                    {formatIncidentStatus(incident)}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
