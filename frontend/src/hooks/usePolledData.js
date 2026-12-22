import { useEffect, useState } from "react";

import {
  getIncidents,
  getStats,
} from "../api/client";

const POLL_INTERVAL_MS = 5000;

export function usePolledData() {
  const [stats, setStats] = useState(null);
  const [incidents, setIncidents] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;

    async function fetchAll() {
      try {
        const [statsData, incidentsData] =
          await Promise.all([
            getStats(),
            getIncidents({ pageSize: 5 }),
          ]);

        if (cancelled) {
          return;
        }

        setStats(statsData);

        setIncidents(incidentsData.items);

        setError(null);
      } catch (err) {
        if (!cancelled) {
          setError(
            err.message ||
              "No se pudieron cargar los datos del dashboard."
          );
        }
      }
    }

    fetchAll();

    const interval = setInterval(
      fetchAll,
      POLL_INTERVAL_MS
    );

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  return {
    stats,
    incidents,
    error,
  };
}