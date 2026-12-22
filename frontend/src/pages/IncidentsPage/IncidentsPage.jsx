import ConnectionBanner from "../../components/ConnectionBanner/ConnectionBanner";
import HistoryPagination from "../../components/HistoryPagination/HistoryPagination";
import IncidentsTable from "../../components/IncidentsTable/IncidentsTable";
import { useIncidents } from "../../hooks/useIncidents";
import { useSensors } from "../../hooks/useSensors";

import styles from "./IncidentsPage.module.css";

const STATUS_VALUES = {
  all: null,
  open: true,
  closed: false,
};

export default function IncidentsPage() {
  const {
    incidents,
    pagination,
    query,
    loading,
    error,
    updateQuery,
  } = useIncidents();

  const { sensors, error: sensorsError } = useSensors();

  const pageError = error || sensorsError;

  const selectedStatus = Object.keys(STATUS_VALUES).find(
    (key) => STATUS_VALUES[key] === query.isOpen
  );

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <p className={styles.eyebrow}>Salidas de rango</p>

        <h1 className={styles.title}>Incidentes</h1>

        <p className={styles.description}>
          Cada incidente agrupa las lecturas seguidas fuera del rango
          permitido de un equipo. La causa es una estimación según la
          puerta, los cortes de datos y la temperatura.
        </p>
      </header>

      {pageError && (
        <ConnectionBanner>
          No se pudieron cargar los incidentes: {pageError}
        </ConnectionBanner>
      )}

      <div className={styles.filters}>
        <label className={styles.field}>
          <span>Sensor</span>

          <select
            value={query.sensorId}
            onChange={(event) =>
              updateQuery({ sensorId: event.target.value })
            }
          >
            <option value="">Todos los sensores</option>

            {sensors.map((sensor) => (
              <option key={sensor.id} value={sensor.id}>
                {sensor.id} — {sensor.name}
              </option>
            ))}
          </select>
        </label>

        <label className={styles.field}>
          <span>Estado</span>

          <select
            value={selectedStatus}
            onChange={(event) =>
              updateQuery({
                isOpen: STATUS_VALUES[event.target.value],
              })
            }
          >
            <option value="all">Todos</option>
            <option value="open">En curso</option>
            <option value="closed">Terminados</option>
          </select>
        </label>
      </div>

      <IncidentsTable
        incidents={incidents}
        loading={loading}
        emptyMessage="No hay incidentes con los filtros seleccionados."
      />

      <HistoryPagination
        pagination={pagination}
        itemLabel="incidentes"
        onPageChange={(page) => updateQuery({ page })}
        onPageSizeChange={(pageSize) => updateQuery({ pageSize })}
      />
    </div>
  );
}
