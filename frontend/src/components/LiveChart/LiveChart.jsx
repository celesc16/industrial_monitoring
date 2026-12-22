import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { formatNumber } from "../../utils/formatNumber";
import { formatDoor, formatTempRange } from "../../utils/formatReading";
import {
  buildAnomalyBands,
  buildChartData,
  getTemperatureDomain,
  getTemperatureTicks,
} from "./chartData";
import styles from "./LiveChart.module.css";

const SYNC_ID = "live-telemetry";
const Y_AXIS_WIDTH = 40;
const CHART_MARGIN = { top: 8, right: 28, left: 0, bottom: 8 };
const TICK_STYLE = {
  fontFamily: "var(--font-mono)",
  fontSize: 11,
  fill: "var(--color-text-faint)",
};

const COLORS = {
  temperature: "var(--color-temp)",
  humidity: "var(--color-humidity)",
  door: "var(--color-door)",
};

function TooltipRow({ color, label, value }) {
  return (
    <div className={styles.tooltipRow}>
      <span className={styles.tooltipSwatch} style={{ background: color }} />
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function ReadingTooltip({ active, payload }) {
  const reading = payload?.[0]?.payload;

  if (!active || !reading) return null;

  return (
    <div className={styles.tooltip}>
      <div className={styles.tooltipTime}>{reading.time}</div>
      <TooltipRow
        color={COLORS.temperature}
        label="Temperatura"
        value={`${formatNumber(reading.temperature)} °C`}
      />
      <TooltipRow
        color={COLORS.humidity}
        label="Humedad"
        value={
          reading.humidity === null
            ? "—"
            : `${formatNumber(reading.humidity)} %`
        }
      />
      <TooltipRow
        color={COLORS.door}
        label="Puerta"
        value={formatDoor(reading.door_open)}
      />
    </div>
  );
}

// Los gráficos están sincronizados: el detalle completo se muestra en el
// de temperatura y los otros dos solo marcan el mismo instante.
const cursorOnlyTooltip = <Tooltip content={() => null} />;

function PlotTitle({ color, label, detail }) {
  return (
    <div className={styles.plotTitle}>
      <span className={styles.legendSwatch} style={{ background: color }} />
      <span>{label}</span>
      {detail && <span className={styles.plotDetail}>{detail}</span>}
    </div>
  );
}

export default function LiveChart({ points, range = null }) {
  const data = buildChartData(points);
  const anomalyBands = buildAnomalyBands(data);
  const hasDoorData = data.some((item) => item.door !== null);
  const temperatureDomain = data.length
    ? getTemperatureDomain(data, range)
    : null;
  const formatTick = (index) => data[index]?.time ?? "";

  return (
    <div className={`panel ${styles.card}`}>
      <div className="panel__header">
        <h2 className="panel__title">Telemetría en vivo</h2>

        <div className={styles.legend}>
          {range && (
            <span className={styles.legendItem}>
              <span className={`${styles.legendBand} ${styles.rangeBand}`} />
              Rango permitido: {formatTempRange(range)}
            </span>
          )}

          <span className={styles.legendItem}>
            <span className={`${styles.legendBand} ${styles.anomalyBand}`} />
            Fuera de rango
          </span>
        </div>
      </div>

      <div className={styles.canvas}>
        {data.length === 0 ? (
          <div className="empty-state">
            Sin señal todavía.
          </div>
        ) : (
          <>
            <PlotTitle color={COLORS.temperature} label="Temperatura (°C)" />
            <ResponsiveContainer width="100%" height={228}>
              <LineChart data={data} margin={CHART_MARGIN} syncId={SYNC_ID}>
                <CartesianGrid
                  stroke="var(--color-border-soft)"
                  vertical={false}
                />
                <XAxis dataKey="index" hide />
                <YAxis
                  domain={temperatureDomain}
                  ticks={getTemperatureTicks(temperatureDomain, range)}
                  interval={0}
                  stroke="var(--color-border)"
                  tick={TICK_STYLE}
                  width={Y_AXIS_WIDTH}
                  allowDecimals={false}
                />
                <Tooltip content={<ReadingTooltip />} />

                {range && (
                  <ReferenceArea
                    y1={range.min}
                    y2={range.max}
                    fill="var(--color-success)"
                    fillOpacity={0.1}
                  />
                )}

                {anomalyBands.map((band) => (
                  <ReferenceArea
                    key={band.x1}
                    x1={band.x1}
                    x2={band.x2}
                    fill="var(--color-danger)"
                    fillOpacity={0.12}
                  />
                ))}

                {range &&
                  [range.min, range.max].map((limit) => (
                    <ReferenceLine
                      key={limit}
                      y={limit}
                      stroke="var(--color-success)"
                      strokeDasharray="4 4"
                    />
                  ))}

                <Line
                  type="monotone"
                  dataKey="temperature"
                  stroke={COLORS.temperature}
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>

            <PlotTitle color={COLORS.humidity} label="Humedad (%)" />
            <ResponsiveContainer width="100%" height={118}>
              <LineChart data={data} margin={CHART_MARGIN} syncId={SYNC_ID}>
                <CartesianGrid
                  stroke="var(--color-border-soft)"
                  vertical={false}
                />
                <XAxis dataKey="index" hide />
                <YAxis
                  domain={[
                    (min) => Math.max(Math.floor(min - 2), 0),
                    (max) => Math.min(Math.ceil(max + 2), 100),
                  ]}
                  stroke="var(--color-border)"
                  tick={TICK_STYLE}
                  tickCount={3}
                  interval={0}
                  width={Y_AXIS_WIDTH}
                  allowDecimals={false}
                />
                {cursorOnlyTooltip}
                <Line
                  type="monotone"
                  dataKey="humidity"
                  stroke={COLORS.humidity}
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>

            <PlotTitle
              color={COLORS.door}
              label="Puerta abierta"
              detail={hasDoorData ? null : "sin datos de puerta"}
            />
            <ResponsiveContainer width="100%" height={66}>
              <AreaChart data={data} margin={CHART_MARGIN} syncId={SYNC_ID}>
                <XAxis
                  dataKey="index"
                  tickFormatter={formatTick}
                  stroke="var(--color-border)"
                  tick={TICK_STYLE}
                  minTickGap={40}
                />
                <YAxis
                  domain={[0, 1]}
                  tick={false}
                  axisLine={false}
                  tickLine={false}
                  width={Y_AXIS_WIDTH}
                />
                {cursorOnlyTooltip}
                <Area
                  type="stepAfter"
                  dataKey="door"
                  stroke={COLORS.door}
                  strokeWidth={2}
                  fill={COLORS.door}
                  fillOpacity={0.35}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </>
        )}
      </div>
    </div>
  );
}
