// @vitest-environment jsdom
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { API_V1 } from "../../config";
import IncidentsPage from "./IncidentsPage";

const INCIDENT = {
  id: 1,
  sensor_id: "SENSOR-001",
  sensor_name: "Heladera de vacunas",
  started_at: "2026-12-01T12:00:00",
  last_anomaly_at: "2026-12-01T12:02:00",
  ended_at: null,
  end_reason: null,
  duration_seconds: 125,
  readings_count: 25,
  peak_temperature: 12.4,
  min_temp: 2,
  max_temp: 8,
  probable_cause: "puerta_abierta",
};

function mockFetch(items) {
  return vi.fn().mockImplementation((url) =>
    Promise.resolve({
      ok: true,
      status: 200,
      json: async () =>
        url === `${API_V1}/sensors`
          ? [{ id: "SENSOR-001", name: "Heladera de vacunas" }]
          : {
              items,
              pagination: {
                page: 1,
                page_size: 20,
                total_items: items.length,
                total_pages: items.length ? 1 : 0,
              },
            },
    })
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("IncidentsPage", () => {
  it("shows duration, probable cause and status", async () => {
    vi.stubGlobal("fetch", mockFetch([INCIDENT]));
    render(<IncidentsPage />);

    expect(await screen.findByText("2 min 5 s")).toBeInTheDocument();
    expect(screen.getByText("Puerta abierta")).toBeInTheDocument();
    expect(
      screen.getByText("En curso", { selector: "span" })
    ).toBeInTheDocument();
  });

  it("requests only open incidents when filtered", async () => {
    const fetchMock = mockFetch([]);
    vi.stubGlobal("fetch", fetchMock);
    render(<IncidentsPage />);

    await userEvent.selectOptions(
      screen.getByLabelText("Estado"),
      "open"
    );

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          url.includes("/incidents?page=1&page_size=20&is_open=true")
        )
      ).toBe(true)
    );
  });
});
