import { describe, expect, it } from "vitest";

import {
  formatCause,
  formatDuration,
  formatIncidentStatus,
} from "./formatIncident";

describe("formatDuration", () => {
  it.each([
    [0, "0 s"],
    [45.4, "45 s"],
    [59.7, "1 min"],
    [125, "2 min 5 s"],
    [3600, "1 h 0 min"],
    [7500, "2 h 5 min"],
    [97200, "1 d 3 h"],
  ])("formats %s seconds as %s", (seconds, expected) => {
    expect(formatDuration(seconds)).toBe(expected);
  });
});

describe("formatIncidentStatus", () => {
  it("distinguishes open, recovered and interrupted incidents", () => {
    expect(formatIncidentStatus({ ended_at: null })).toBe("En curso");
    expect(
      formatIncidentStatus({
        ended_at: "2026-12-01T12:00:00",
        end_reason: "recuperado",
      })
    ).toBe("Recuperado");
    expect(
      formatIncidentStatus({
        ended_at: "2026-12-01T12:00:00",
        end_reason: "sin_datos",
      })
    ).toBe("Sin datos");
  });
});

describe("formatCause", () => {
  it("falls back to undetermined", () => {
    expect(formatCause("puerta_abierta")).toBe("Puerta abierta");
    expect(formatCause("otra")).toBe("Sin determinar");
  });
});
