import { describe, expect, it } from "vitest";

import { formatNumber } from "./formatNumber";
import {
  formatDoor,
  formatTempRange,
  getTempRange,
} from "./formatReading";

describe("formatDoor", () => {
  it("distinguishes open, closed and unknown", () => {
    expect(formatDoor(true)).toBe("Abierta");
    expect(formatDoor(false)).toBe("Cerrada");
    expect(formatDoor(null)).toBe("—");
    expect(formatDoor(undefined)).toBe("—");
  });
});

describe("temperature range", () => {
  it("reads and formats the equipment range", () => {
    const range = getTempRange({ min_temp: 2, max_temp: 8.5 });

    expect(range).toEqual({ min: 2, max: 8.5 });
    expect(formatTempRange(range)).toBe("2 a 8,5 °C");
  });

  it("returns null when the sensor has no range", () => {
    expect(getTempRange(null)).toBeNull();
    expect(getTempRange({ min_temp: 2, max_temp: null })).toBeNull();
    expect(formatTempRange(null)).toBe("—");
  });
});

describe("formatNumber", () => {
  it("does not turn a missing value into zero", () => {
    expect(formatNumber(null)).toBe("—");
    expect(formatNumber(undefined)).toBe("—");
    expect(formatNumber(0)).toBe("0,00");
  });
});
