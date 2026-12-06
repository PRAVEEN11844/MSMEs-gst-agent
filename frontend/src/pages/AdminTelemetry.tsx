import React, { useState, useEffect } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  Users,
  Server,
  AlertTriangle,
  CheckCircle2,
  Clock,
  ShieldCheck,
  TrendingUp,
  Cpu,
  RefreshCw,
  FileText,
  Search,
  Filter,
  Layers,
  ArrowUpRight,
  ArrowDownRight,
  Bot,
  Zap,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import { useAuth } from "../contexts/AuthContext";
import { Button } from "../components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/tabs";

interface OverviewData {
  time_window_days: number;
  kpis: {
    dau: number;
    wau: number;
    mau: number;
    total_events: number;
    total_api_requests: number;
    api_success_rate: number;
    api_error_rate: number;
    avg_latency_ms: number;
    p95_latency_ms: number;
    upload_completion_rate: number;
  };
  top_pages: { name: string; count: number }[];
  top_features: { name: string; count: number }[];
  recent_events_count: number;
}

interface UsageData {
  time_window_days: number;
  daily_active_users_trend: { date: string; active_users: number }[];
  event_counts_by_name: { name: string; count: number }[];
  feature_adoption: Record<string, number>;
  workflow_conversion: Record<string, { started: number; completed: number; failed: number }>;
}

interface HealthData {
  time_window_days: number;
  total_requests: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  error_rate_percent: number;
  dependencies: {
    name: string;
    total_calls: number;
    avg_latency_ms: number;
    error_count: number;
    success_rate: number;
  }[];
  status_code_distribution: Record<string, number>;
  active_alerts: { severity: string; type: string; message: string }[];
}

interface ErrorsData {
  time_window_days: number;
  total_errors: number;
  backend_errors: { error_type: string; count: number; last_occurred: string; sample_context: any }[];
  frontend_errors: { error_type: string; count: number; last_occurred: string; sample_context: any }[];
}

const COLORS = [
  "hsl(224, 76%, 48%)",
  "hsl(160, 84%, 39%)",
  "hsl(38, 92%, 50%)",
  "hsl(280, 60%, 55%)",
  "hsl(0, 84%, 60%)",
  "hsl(190, 70%, 45%)",
];

export const AdminTelemetry: React.FC = () => {
  const { user } = useAuth();
  const [days, setDays] = useState<number>(7);
  const [activeTab, setActiveTab] = useState("overview");
  const [isLoading, setIsLoading] = useState(false);

  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [usage, setUsage] = useState<UsageData | null>(null);
  const [health, setHealth] = useState<HealthData | null>(null);
  const [errors, setErrors] = useState<ErrorsData | null>(null);
  const [recentEvents, setRecentEvents] = useState<any[]>([]);

  const fetchWithAuth = async (endpoint: string) => {
    const token = user ? await user.getIdToken() : "";
    const headers: Record<string, string> = {};
    if (token) headers["Authorization"] = `Bearer ${token}`;
    // Fallback development admin key
    headers["X-Admin-Key"] = "finsight-telemetry-admin-secret-2026";

    const res = await fetch(endpoint, { headers });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  };

  const loadData = async () => {
    setIsLoading(true);
    try {
      const [ov, us, hl, er, ev] = await Promise.all([
        fetchWithAuth(`/api/admin/telemetry/overview?days=${days}`),
        fetchWithAuth(`/api/admin/telemetry/usage?days=${days}`),
        fetchWithAuth(`/api/admin/telemetry/health?days=${days}`),
        fetchWithAuth(`/api/admin/telemetry/errors?days=${days}`),
        fetchWithAuth(`/api/admin/telemetry/events?limit=30`),
      ]);
      setOverview(ov);
      setUsage(us);
      setHealth(hl);
      setErrors(er);
      setRecentEvents(ev.events || []);
    } catch (err) {
      console.error("Failed loading telemetry:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [days]);

  return (
    <div className="p-4 md:p-6 space-y-6 max-w-7xl mx-auto">
      {/* Header bar */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg gradient-primary flex items-center justify-center text-primary-foreground shadow-sm">
              <Activity className="w-4 h-4" />
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              System Observability & Telemetry
            </h1>
            <span className="text-xs bg-primary/10 text-primary font-medium px-2.5 py-0.5 rounded-full">
              Admin Only
            </span>
          </div>
          <p className="text-sm text-muted-foreground mt-0.5">
            Observational monitoring, user engagement metrics, and OpenTelemetry health
          </p>
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-3 w-full sm:w-auto">
          <div className="flex items-center bg-card border border-border rounded-lg p-1 text-xs font-medium">
            {[1, 7, 30].map((d) => (
              <button
                key={d}
                onClick={() => setDays(d)}
                className={`px-3 py-1 rounded-md transition-colors ${
                  days === d
                    ? "bg-primary text-primary-foreground font-semibold shadow-xs"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {d === 1 ? "24h" : `${d}d`}
              </button>
            ))}
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={loadData}
            disabled={isLoading}
            className="flex items-center gap-1.5 h-8 text-xs"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* Active Operational Alerts Banner */}
      {health && health.active_alerts.length > 0 && (
        <div className="space-y-2">
          {health.active_alerts.map((al, idx) => (
            <div
              key={idx}
              className={`p-3 rounded-xl border flex items-center gap-3 text-sm ${
                al.severity === "high"
                  ? "bg-destructive/10 border-destructive/30 text-destructive"
                  : "bg-amber-500/10 border-amber-500/30 text-amber-600 dark:text-amber-400"
              }`}
            >
              <AlertTriangle className="w-5 h-5 flex-shrink-0" />
              <div className="flex-1">
                <span className="font-semibold text-xs tracking-wider uppercase mr-2">
                  [{al.type}]
                </span>
                <span>{al.message}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* KPI Cards */}
      {overview && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
            <div className="flex items-center justify-between text-muted-foreground mb-1">
              <span className="text-xs font-medium">Daily Active Users</span>
              <Users className="w-4 h-4 text-primary" />
            </div>
            <div className="text-2xl font-bold text-foreground">{overview.kpis.dau}</div>
            <p className="text-xs text-muted-foreground mt-1">
              WAU: <strong>{overview.kpis.wau}</strong> • MAU: <strong>{overview.kpis.mau}</strong>
            </p>
          </div>

          <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
            <div className="flex items-center justify-between text-muted-foreground mb-1">
              <span className="text-xs font-medium">API Requests Handled</span>
              <Server className="w-4 h-4 text-emerald-500" />
            </div>
            <div className="text-2xl font-bold text-foreground">
              {overview.kpis.total_api_requests.toLocaleString()}
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              Success: <strong className="text-emerald-500">{overview.kpis.api_success_rate}%</strong>
            </p>
          </div>

          <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
            <div className="flex items-center justify-between text-muted-foreground mb-1">
              <span className="text-xs font-medium">Avg / P95 Latency</span>
              <Clock className="w-4 h-4 text-amber-500" />
            </div>
            <div className="text-2xl font-bold text-foreground">
              {overview.kpis.avg_latency_ms} <span className="text-xs font-normal">ms</span>
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              P95: <strong>{overview.kpis.p95_latency_ms} ms</strong>
            </p>
          </div>

          <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
            <div className="flex items-center justify-between text-muted-foreground mb-1">
              <span className="text-xs font-medium">Upload Completion Rate</span>
              <ShieldCheck className="w-4 h-4 text-primary" />
            </div>
            <div className="text-2xl font-bold text-foreground">
              {overview.kpis.upload_completion_rate}%
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              Total events: <strong>{overview.kpis.total_events}</strong>
            </p>
          </div>
        </div>
      )}

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList className="bg-muted/50 p-1 border border-border/60">
          <TabsTrigger value="overview" className="text-xs">
            Overview & Trends
          </TabsTrigger>
          <TabsTrigger value="user_behavior" className="text-xs">
            User Behaviour & Adoption
          </TabsTrigger>
          <TabsTrigger value="system_health" className="text-xs">
            System Observability & OTEL
          </TabsTrigger>
          <TabsTrigger value="errors" className="text-xs">
            Errors & Exceptions
          </TabsTrigger>
          <TabsTrigger value="event_stream" className="text-xs">
            Sanitized Event Stream
          </TabsTrigger>
        </TabsList>

        {/* TAB 1: OVERVIEW & TRENDS */}
        <TabsContent value="overview" className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* DAU Trend Chart */}
            <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
              <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-primary" /> Active Users Trend ({days} Days)
              </h3>
              <div className="h-64">
                {usage?.daily_active_users_trend && usage.daily_active_users_trend.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={usage.daily_active_users_trend}>
                      <defs>
                        <linearGradient id="userGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="hsl(224, 76%, 48%)" stopOpacity={0.4} />
                          <stop offset="95%" stopColor="hsl(224, 76%, 48%)" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="active_users"
                        name="Active Users"
                        stroke="hsl(224, 76%, 48%)"
                        fill="url(#userGrad)"
                        strokeWidth={2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex items-center justify-center h-full text-xs text-muted-foreground">
                    No active user data in this time window.
                  </div>
                )}
              </div>
            </div>

            {/* Top Pages */}
            <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
              <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                <Layers className="w-4 h-4 text-emerald-500" /> Most Visited Pages
              </h3>
              <div className="space-y-3">
                {overview?.top_pages && overview.top_pages.length > 0 ? (
                  overview.top_pages.map((p, i) => (
                    <div key={i} className="flex items-center justify-between text-sm">
                      <span className="font-mono text-xs bg-muted px-2 py-0.5 rounded text-foreground">
                        /{p.name}
                      </span>
                      <span className="text-xs font-semibold text-muted-foreground">
                        {p.count} views
                      </span>
                    </div>
                  ))
                ) : (
                  <div className="text-xs text-muted-foreground py-10 text-center">
                    No page view events recorded yet.
                  </div>
                )}
              </div>
            </div>
          </div>
        </TabsContent>

        {/* TAB 2: USER BEHAVIOUR & ADOPTION */}
        <TabsContent value="user_behavior" className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Feature Adoption Breakdown */}
            <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
              <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                <Zap className="w-4 h-4 text-amber-500" /> Feature Engagement
              </h3>
              <div className="space-y-2">
                {usage?.feature_adoption &&
                  Object.entries(usage.feature_adoption).map(([feat, cnt], i) => (
                    <div key={i} className="flex items-center justify-between p-2.5 rounded-lg bg-muted/30">
                      <span className="text-sm font-medium text-foreground">{feat}</span>
                      <span className="text-xs font-bold bg-primary/10 text-primary px-2.5 py-0.5 rounded-full">
                        {cnt} interactions
                      </span>
                    </div>
                  ))}
              </div>
            </div>

            {/* Workflow Conversion Rates */}
            <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
              <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-primary" /> Workflow Conversion & Completion
              </h3>
              <div className="space-y-4">
                {usage?.workflow_conversion &&
                  Object.entries(usage.workflow_conversion).map(([wf, stats], i) => {
                    const started = stats.started;
                    const completed = stats.completed;
                    const rate = started > 0 ? Math.round((completed / started) * 100) : 100;
                    return (
                      <div key={i} className="space-y-1.5">
                        <div className="flex justify-between text-xs">
                          <span className="font-medium text-foreground capitalize">
                            {wf.replace("_", " ")} Flow
                          </span>
                          <span className="font-semibold text-muted-foreground">
                            {completed} / {started || completed} ({rate}%)
                          </span>
                        </div>
                        <div className="w-full h-2 bg-muted rounded-full overflow-hidden">
                          <div
                            className="h-full bg-primary transition-all rounded-full"
                            style={{ width: `${Math.min(rate, 100)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
              </div>
            </div>
          </div>
        </TabsContent>

        {/* TAB 3: SYSTEM OBSERVABILITY & OTEL */}
        <TabsContent value="system_health" className="space-y-4">
          <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
            <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
              <Server className="w-4 h-4 text-emerald-500" /> Core Dependencies & External Services
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              {health?.dependencies.map((dep, i) => (
                <div key={i} className="p-3 rounded-lg border border-border/80 bg-muted/20 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-foreground">{dep.name}</span>
                    <span
                      className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${
                        dep.success_rate >= 95
                          ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                          : "bg-destructive/10 text-destructive"
                      }`}
                    >
                      {dep.success_rate}% OK
                    </span>
                  </div>
                  <div className="text-lg font-bold text-foreground">
                    {dep.avg_latency_ms} <span className="text-xs font-normal">ms</span>
                  </div>
                  <div className="text-[11px] text-muted-foreground flex justify-between">
                    <span>Total Calls: {dep.total_calls}</span>
                    <span>Errors: {dep.error_count}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* HTTP Status Distribution */}
          <div className="bg-card border border-border p-4 rounded-xl shadow-xs">
            <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
              <Activity className="w-4 h-4 text-primary" /> HTTP Status Code Distribution
            </h3>
            <div className="flex flex-wrap gap-3">
              {health &&
                Object.entries(health.status_code_distribution).map(([code, count], idx) => (
                  <div
                    key={idx}
                    className="px-3 py-1.5 rounded-lg border border-border bg-card flex items-center gap-2 text-xs"
                  >
                    <span
                      className={`font-mono font-bold ${
                        code.startsWith("2")
                          ? "text-emerald-500"
                          : code.startsWith("4")
                          ? "text-amber-500"
                          : "text-destructive"
                      }`}
                    >
                      {code}
                    </span>
                    <span className="text-muted-foreground font-medium">{count} requests</span>
                  </div>
                ))}
            </div>
          </div>
        </TabsContent>

        {/* TAB 4: ERRORS & EXCEPTIONS */}
        <TabsContent value="errors" className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Backend Exceptions */}
            <div className="bg-card border border-border p-4 rounded-xl shadow-xs space-y-3">
              <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-destructive" /> Backend Exceptions
              </h3>
              {errors?.backend_errors && errors.backend_errors.length > 0 ? (
                errors.backend_errors.map((err, i) => (
                  <div key={i} className="p-3 rounded-lg border border-border/80 bg-muted/20 space-y-1">
                    <div className="flex justify-between items-center text-xs">
                      <span className="font-mono font-bold text-destructive">{err.error_type}</span>
                      <span className="text-muted-foreground">{err.count} times</span>
                    </div>
                    <p className="text-[11px] text-muted-foreground">
                      Last occurred: {err.last_occurred}
                    </p>
                  </div>
                ))
              ) : (
                <div className="text-xs text-muted-foreground py-8 text-center">
                  No backend exceptions recorded.
                </div>
              )}
            </div>

            {/* Frontend Runtime Errors */}
            <div className="bg-card border border-border p-4 rounded-xl shadow-xs space-y-3">
              <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-500" /> Frontend Runtime Errors
              </h3>
              {errors?.frontend_errors && errors.frontend_errors.length > 0 ? (
                errors.frontend_errors.map((err, i) => (
                  <div key={i} className="p-3 rounded-lg border border-border/80 bg-muted/20 space-y-1">
                    <div className="flex justify-between items-center text-xs">
                      <span className="font-mono font-bold text-amber-500">{err.error_type}</span>
                      <span className="text-muted-foreground">{err.count} times</span>
                    </div>
                    <p className="text-[11px] text-muted-foreground">
                      Last occurred: {err.last_occurred}
                    </p>
                  </div>
                ))
              ) : (
                <div className="text-xs text-muted-foreground py-8 text-center">
                  No frontend errors captured.
                </div>
              )}
            </div>
          </div>
        </TabsContent>

        {/* TAB 5: SANITIZED EVENT STREAM */}
        <TabsContent value="event_stream" className="space-y-4">
          <div className="bg-card border border-border rounded-xl shadow-xs overflow-hidden">
            <div className="p-4 border-b border-border flex items-center justify-between">
              <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                <FileText className="w-4 h-4 text-primary" /> Live Sanitized Telemetry Ingestion Log
              </h3>
              <span className="text-xs text-muted-foreground">PII Scrubbed & Pseudonymized</span>
            </div>
            <div className="divide-y divide-border/60 max-h-[500px] overflow-y-auto">
              {recentEvents.length > 0 ? (
                recentEvents.map((ev, i) => (
                  <div key={i} className="p-3 hover:bg-muted/30 transition-colors text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-bold text-primary">{ev.event_name}</span>
                      <span className="text-muted-foreground">
                        {new Date(ev.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-2 text-muted-foreground text-[11px]">
                      <span>Category: {ev.category}</span>
                      {ev.anonymous_id && <span>Anon ID: {ev.anonymous_id.substring(0, 14)}...</span>}
                      {ev.properties && Object.keys(ev.properties).length > 0 && (
                        <span className="font-mono bg-muted px-1.5 py-0.5 rounded text-[10px]">
                          {JSON.stringify(ev.properties).substring(0, 80)}
                        </span>
                      )}
                    </div>
                  </div>
                ))
              ) : (
                <div className="p-8 text-center text-xs text-muted-foreground">
                  No recent events available.
                </div>
              )}
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
};

