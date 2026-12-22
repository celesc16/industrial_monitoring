import { formatNumber } from "../../utils/formatNumber";
import {
  formatDoor,
  formatTempRange,
  getTempRange,
} from "../../utils/formatReading";
import styles from "./SensorReadout.module.css";

export default function SensorReadout({ latest, sensor }) {
  const readouts = [
    {
      label: "Temperatura",
      value: formatNumber(latest?.temperature),
      unit: "°C",
    },
    {
      label: "Humedad",
      value: formatNumber(latest?.humidity),
      unit: "%",
    },
    { label: "Puerta", value: formatDoor(latest?.door_open) },
  ];

  return (
    <div className="panel">
      <div className="panel__header">
        <h2 className="panel__title">
          Sensor {latest?.sensor_id ?? sensor?.id ?? "—"}
        </h2>
        {latest && (
          <span className={`badge ${latest.is_anomaly ? "badge--danger" : "badge--success"}`}>
            {latest.is_anomaly ? "Fuera de rango" : "En rango"}
          </span>
        )}
      </div>

      <div className={styles.readouts}>
        {readouts.map((r) => (
          <div key={r.label} className={styles.readout}>
            <span className={styles.label}>{r.label}</span>
            <span className={styles.value}>
              {r.value}
              {r.unit && <span className={styles.unit}>{r.unit}</span>}
            </span>
          </div>
        ))}

        <div className={styles.readout}>
          <span className={styles.label}>Rango permitido</span>
          <span className={styles.range}>
            {formatTempRange(getTempRange(sensor))}
          </span>
        </div>
      </div>
    </div>
  );
}
