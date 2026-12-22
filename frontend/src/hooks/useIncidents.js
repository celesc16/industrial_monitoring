import { useCallback, useEffect, useState } from "react";

import { getIncidents } from "../api/client";

const POLL_INTERVAL_MS = 5000;

const INITIAL_QUERY = {
  page: 1,
  pageSize: 20,
  sensorId: "",
  isOpen: null,
};

const EMPTY_PAGINATION = {
  page: 1,
  page_size: INITIAL_QUERY.pageSize,
  total_items: 0,
  total_pages: 0,
};

export function useIncidents() {
  const [query, setQuery] = useState(INITIAL_QUERY);
  const [incidents, setIncidents] = useState([]);
  const [pagination, setPagination] = useState(EMPTY_PAGINATION);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const data = await getIncidents(query);

        if (cancelled) {
          return;
        }

        setIncidents(data.items);
        setPagination(data.pagination);
        setError(null);
      } catch (err) {
        if (!cancelled) {
          setError(err.message);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    load();

    const interval = setInterval(load, POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [query]);

  // Cambiar un filtro o el tamaño de página vuelve a la primera.
  const updateQuery = useCallback((changes) => {
    setQuery((current) => ({ ...current, page: 1, ...changes }));
  }, []);

  return {
    incidents,
    pagination,
    query,
    loading,
    error,
    updateQuery,
  };
}
