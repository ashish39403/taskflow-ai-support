import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type {
  ActivityTrendPoint,
  CategoryBreakdownPoint,
} from "@/api/contracts";

/* Recharts renders into plain SVG; wrappers provide accessible summaries. */

const AXIS_TICK = { fontSize: 11, fill: "var(--muted-foreground)" };
const GRID_STROKE = "var(--border)";

function formatDay(value: string): string {
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function TicketTrendChart({ data }: { data: ActivityTrendPoint[] }) {
  const hasData = data.some(
    (p) => p.total > 0 || p.ai_resolved > 0 || p.escalated > 0,
  );
  return (
    <figure className="space-y-2">
      <figcaption className="sr-only">
        Ticket volume, resolutions, and escalations by day for the selected
        window.
      </figcaption>
      {hasData ? (
        <div
          className="h-56 w-full"
          role="img"
          aria-label="Daily ticket trends"
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart
              data={data}
              margin={{ top: 8, right: 8, bottom: 0, left: -16 }}
            >
              <CartesianGrid
                stroke={GRID_STROKE}
                strokeDasharray="3 3"
                vertical={false}
              />
              <XAxis
                dataKey="date"
                tickFormatter={formatDay}
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
                allowDecimals={false}
              />
              <Tooltip
                labelFormatter={(label) => formatDay(String(label))}
                contentStyle={{
                  borderRadius: 8,
                  border: "1px solid var(--border)",
                  background: "var(--popover)",
                  color: "var(--popover-foreground)",
                  fontSize: 12,
                }}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line
                type="monotone"
                dataKey="total"
                name="Total"
                stroke="var(--chart-4)"
                strokeWidth={2}
                dot={false}
              />
              <Line
                type="monotone"
                dataKey="ai_resolved"
                name="AI-resolved"
                stroke="var(--chart-1)"
                strokeWidth={2}
                dot={false}
              />
              <Line
                type="monotone"
                dataKey="human_resolved"
                name="Human-resolved"
                stroke="var(--chart-2)"
                strokeWidth={2}
                dot={false}
              />
              <Line
                type="monotone"
                dataKey="escalated"
                name="Escalated"
                stroke="var(--chart-3)"
                strokeWidth={2}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="flex h-56 items-center justify-center rounded-md border border-dashed border-border text-sm text-muted-foreground">
          No activity in this window.
        </div>
      )}
      {/* Text alternative */}
      <table className="sr-only">
        <caption>Daily ticket trends</caption>
        <thead>
          <tr>
            <th>Date</th>
            <th>Total</th>
            <th>AI-resolved</th>
            <th>Human-resolved</th>
            <th>Escalated</th>
          </tr>
        </thead>
        <tbody>
          {data.map((p) => (
            <tr key={p.date}>
              <td>{p.date}</td>
              <td>{p.total}</td>
              <td>{p.ai_resolved}</td>
              <td>{p.human_resolved}</td>
              <td>{p.escalated}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

const BREAKDOWN_COLORS = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
  "var(--chart-5)",
  "var(--muted-foreground)",
];

export function CategoryBreakdownChart({
  data,
}: {
  data: CategoryBreakdownPoint[];
}) {
  const hasData = data.some((p) => p.count > 0);
  return (
    <figure className="space-y-2">
      <figcaption className="sr-only">
        Ticket count by category in the selected window.
      </figcaption>
      {hasData ? (
        <div
          className="h-56 w-full"
          role="img"
          aria-label="Ticket volume by category"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={data}
              layout="vertical"
              margin={{ top: 4, right: 12, bottom: 4, left: 8 }}
            >
              <CartesianGrid
                stroke={GRID_STROKE}
                strokeDasharray="3 3"
                horizontal={false}
              />
              <XAxis
                type="number"
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
                allowDecimals={false}
              />
              <YAxis
                type="category"
                dataKey="category"
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
                width={150}
              />
              <Tooltip
                contentStyle={{
                  borderRadius: 8,
                  border: "1px solid var(--border)",
                  background: "var(--popover)",
                  fontSize: 12,
                }}
              />
              <Bar dataKey="count" name="Tickets" radius={[0, 3, 3, 0]}>
                {data.map((_, i) => (
                  <Cell
                    key={i}
                    fill={BREAKDOWN_COLORS[i % BREAKDOWN_COLORS.length]}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="flex h-56 items-center justify-center rounded-md border border-dashed border-border text-sm text-muted-foreground">
          No categorized tickets in this window.
        </div>
      )}
      <ul className="sr-only">
        {data.map((p) => (
          <li key={p.category}>
            {p.category}: {p.count}
          </li>
        ))}
      </ul>
    </figure>
  );
}

export function ResolutionDonutChart({
  aiResolved,
  humanResolved,
  pendingEscalations,
  other,
}: {
  aiResolved: number;
  humanResolved: number;
  pendingEscalations: number;
  other: number;
}) {
  const data = [
    { name: "AI-resolved", value: aiResolved },
    { name: "Human-resolved", value: humanResolved },
    { name: "Pending escalations", value: pendingEscalations },
    { name: "Other", value: Math.max(0, other) },
  ].filter((d) => d.value > 0);
  const hasData = data.length > 0;
  return (
    <figure className="space-y-2">
      <figcaption className="sr-only">
        Resolution outcomes distribution.
      </figcaption>
      {hasData ? (
        <div
          className="h-56 w-full"
          role="img"
          aria-label="Resolution outcomes"
        >
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                innerRadius={48}
                outerRadius={80}
                paddingAngle={1}
              >
                {data.map((_, i) => (
                  <Cell
                    key={i}
                    fill={BREAKDOWN_COLORS[i % BREAKDOWN_COLORS.length]}
                  />
                ))}
              </Pie>
              <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
            </PieChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="flex h-56 items-center justify-center rounded-md border border-dashed border-border text-sm text-muted-foreground">
          No outcomes in this window.
        </div>
      )}
    </figure>
  );
}
