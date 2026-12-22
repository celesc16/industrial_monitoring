import { describe, expect, it } from "vitest";

import {
  buildAnomalyBands,
  buildChartData,
  getTemperatureDomain,
  getTemperatureTicks,
} from "./chartData";

function reading(overrides = {}) {
  return {
    timestamp: "2026-12-22T15:00:00",
    temperature: 5,
    humidity: 45,
    door_open: false,
    is_anomaly: false,
    ...overrides,
  };
}

describe("buildChartData", () => {
  it("maps cold chain variables and keeps unknown door as null", () => {
    const data = buildChartData([
      reading({ door_open: true }),
      reading(),
      reading({ door_open: null, humidity: null }),
    ]);

    expect(data.map((d) => d.door)).toEqual([1, 0, null]);
    expect(data.map((d) => d.humidity)).toEqual([45, 45, null]);
    expect(data.map((d) => d.index)).toEqual([0, 1, 2]);
  });

  it("shows backend UTC timestamps in Argentina time", () => {
    expect(buildChartData([reading()])[0].time).toBe("12:00:00");
  });
});

describe("buildAnomalyBands", () => {
  it("groups consecutive anomalies", () => {
    const flags = [false, true, true, false, true];
    const data = buildChartData(
      flags.map((is_anomaly) => reading({ is_anomaly }))
    );

    expect(buildAnomalyBands(data)).toEqual([
      { x1: 0, x2: 2 },
      { x1: 3, x2: 4 },
    ]);
  });
});

describe("getTemperatureDomain", () => {
  const range = { min: 2, max: 8 };

  it("keeps the whole allowed range visible", () => {
    const data = buildChartData([reading({ temperature: 5 })]);

    expect(getTemperatureDomain(data, range)).toEqual([1, 9]);
  });

  it("grows when a reading leaves the range", () => {
    const data = buildChartData([reading({ temperature: 12.4 })]);

    expect(getTemperatureDomain(data, range)).toEqual([1, 14]);
  });

  it("works without a range", () => {
    const data = buildChartData([reading({ temperature: 5 })]);

    expect(getTemperatureDomain(data, null)).toEqual([4, 6]);
  });
});

describe("getTemperatureTicks", () => {
  it("always marks the range limits", () => {
    const range = { min: 2, max: 8 };

    expect(getTemperatureTicks([1, 9], range)).toEqual([2, 8]);
    expect(getTemperatureTicks([1, 15], range)).toEqual([2, 8, 15]);
    expect(getTemperatureTicks([-6, 9], range)).toEqual([-6, 2, 8]);
    expect(getTemperatureTicks([4, 6], null)).toBeUndefined();
  });
});
