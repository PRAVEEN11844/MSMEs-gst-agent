import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Lightbulb,
  TrendingUp,
  TrendingDown,
  AlertTriangle,
  AlertCircle,
  Info,
  CheckCircle2,
  Calendar,
  Wallet,
  ArrowRight,
  ShieldAlert,
  Plus,
  Trash2,
  Edit2,
  Bell,
  FileText,
  DollarSign,
  Activity,
  Layers,
  Sparkles,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  BarChart,
  Bar,
  Cell,
  PieChart,
  Pie,
} from "recharts";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  useInsightsStore,
  CategoryBudget,
} from "@/lib/insights-store";
import { BudgetModal } from "@/components/BudgetModal";
import { NotificationBell } from "@/components/NotificationBell";
import { useTelemetry } from "@/hooks/useTelemetry";

const COLORS = [
  "hsl(224, 76%, 48%)",
  "hsl(160, 84%, 39%)",
  "hsl(38, 92%, 50%)",
  "hsl(280, 60%, 55%)",
  "hsl(0, 84%, 60%)",
  "hsl(190, 70%, 45%)",
  "hsl(330, 60%, 50%)",
];

const Insights = () => {
  const {
    summary,
    currentMonth,
    comparison,
    availableMonths,
    selectedMonth,
    alerts,
    budgets,
    budgetTotals,
    notifications,
    unreadCount,
    report,
    isLoading,
    fetchInsightsSummary,
    fetchMonthlyInsights,
    fetchAlerts,
    fetchBudgets,
    deleteBudget,
    fetchNotifications,
    markNotificationRead,
    markAllNotificationsRead,
    fetchMonthlyReport,
    setSelectedMonth,
  } = useInsightsStore();

  const [activeTab, setActiveTab] = useState("overview");
  const [isBudgetModalOpen, setIsBudgetModalOpen] = useState(false);
  const [editingBudget, setEditingBudget] = useState<CategoryBudget | null>(null);
  const [notifFilter, setNotifFilter] = useState<"all" | "unread">("all");
  const { trackEvent } = useTelemetry();

  useEffect(() => {
    trackEvent("insights_viewed", { tab: activeTab }, "user_behavior");
    if (activeTab === "alerts") {
      trackEvent("alert_viewed", { tab: activeTab }, "user_behavior");
    }
  }, [activeTab, trackEvent]);

  useEffect(() => {
    fetchInsightsSummary();
    fetchMonthlyInsights();
    fetchAlerts();
    fetchBudgets();
    fetchNotifications();
    fetchMonthlyReport();
  }, []);

  const handleMonthChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const m = e.target.value;
    setSelectedMonth(m);
  };

  const handleOpenAddBudget = () => {
    setEditingBudget(null);
    setIsBudgetModalOpen(true);
  };

  const handleOpenEditBudget = (b: CategoryBudget) => {
    setEditingBudget(b);
    setIsBudgetModalOpen(true);
  };

  const handleDeleteBudget = async (id: string) => {
    if (confirm("Are you sure you want to delete this category budget?")) {
      await deleteBudget(id, selectedMonth);
    }
  };

  const currentDisplayMonth =
    currentMonth?.month_label ||
    (selectedMonth ? selectedMonth : "Current Month");

  const filteredNotifs =
    notifFilter === "unread"
      ? notifications.filter((n) => !n.read)
      : notifications;

  return (
    <div className="p-4 md:p-6 space-y-6 max-w-7xl mx-auto">
      {/* Header bar */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg gradient-primary flex items-center justify-center text-primary-foreground shadow-sm">
              <Lightbulb className="w-4 h-4" />
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              Smart Financial Insights
            </h1>
          </div>
          <p className="text-sm text-muted-foreground mt-0.5">
            Real-time expenditure tracking, spending deviation detection & AI health monitoring
          </p>
        </div>

        {/* Action toolbar */}
        <div className="flex items-center gap-3 w-full sm:w-auto">
          {/* Month Selector */}
          <div className="flex items-center gap-2 bg-card border border-border px-3 py-1.5 rounded-lg shadow-sm text-sm">
            <Calendar className="w-4 h-4 text-muted-foreground" />
            <select
              value={selectedMonth || (availableMonths.length ? availableMonths[availableMonths.length - 1] : "")}
              onChange={handleMonthChange}
              className="bg-transparent text-foreground text-sm font-medium focus:outline-none cursor-pointer"
            >
              {availableMonths.length === 0 ? (
                <option value="">No months available</option>
              ) : (
                availableMonths.map((m) => (
                  <option key={m} value={m} className="bg-popover text-foreground">
                    {m}
                  </option>
                ))
              )}
            </select>
          </div>

          <NotificationBell />
        </div>
      </div>

      {/* Main Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
        <TabsList className="bg-muted p-1 rounded-xl flex flex-wrap gap-1 w-full sm:w-auto h-auto">
          <TabsTrigger value="overview" className="rounded-lg text-xs md:text-sm gap-1.5 py-2">
            <Activity className="w-3.5 h-3.5" /> Overview & Trends
          </TabsTrigger>
          <TabsTrigger value="comparison" className="rounded-lg text-xs md:text-sm gap-1.5 py-2">
            <TrendingUp className="w-3.5 h-3.5" /> MoM Comparison
          </TabsTrigger>
          <TabsTrigger value="budgets" className="rounded-lg text-xs md:text-sm gap-1.5 py-2">
            <Wallet className="w-3.5 h-3.5" /> Budgets
          </TabsTrigger>
          <TabsTrigger value="alerts" className="rounded-lg text-xs md:text-sm gap-1.5 py-2 relative">
            <ShieldAlert className="w-3.5 h-3.5" /> Alerts & Anomalies
            {alerts.length > 0 && (
              <span className="ml-1 px-1.5 py-0.2 text-[10px] font-bold bg-destructive text-white rounded-full">
                {alerts.length}
              </span>
            )}
          </TabsTrigger>
          <TabsTrigger value="notifications" className="rounded-lg text-xs md:text-sm gap-1.5 py-2 relative">
            <Bell className="w-3.5 h-3.5" /> Notifications
            {unreadCount > 0 && (
              <span className="ml-1 px-1.5 py-0.2 text-[10px] font-bold bg-primary text-white rounded-full">
                {unreadCount}
              </span>
            )}
          </TabsTrigger>
          <TabsTrigger value="report" className="rounded-lg text-xs md:text-sm gap-1.5 py-2">
            <FileText className="w-3.5 h-3.5" /> Monthly Report
          </TabsTrigger>
        </TabsList>

        {/* -------------------------------------------------------------------------------- */}
        {/* TAB 1: OVERVIEW & TRENDS */}
        {/* -------------------------------------------------------------------------------- */}
        <TabsContent value="overview" className="space-y-6">
          {/* Top KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* Total Spend */}
            <div className="p-5 bg-card rounded-xl border border-border shadow-soft flex flex-col justify-between">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">Total Expenditure</span>
                <span className="p-2 rounded-lg bg-primary/10 text-primary">
                  <Wallet className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-3">
                <h3 className="text-2xl font-bold text-foreground">
                  ₹{(currentMonth?.total_expenditure || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                </h3>
                <p className="text-xs text-muted-foreground mt-1">
                  Across {currentMonth?.transaction_count || 0} transaction(s) in {currentDisplayMonth}
                </p>
              </div>
            </div>

            {/* MoM Difference */}
            <div className="p-5 bg-card rounded-xl border border-border shadow-soft flex flex-col justify-between">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">MoM Trend</span>
                <span
                  className={`p-2 rounded-lg ${
                    comparison?.direction === "decreased"
                      ? "bg-emerald-500/10 text-emerald-500"
                      : "bg-amber-500/10 text-amber-500"
                  }`}
                >
                  {comparison?.direction === "decreased" ? (
                    <TrendingDown className="w-4 h-4" />
                  ) : (
                    <TrendingUp className="w-4 h-4" />
                  )}
                </span>
              </div>
              <div className="mt-3">
                <h3 className="text-2xl font-bold text-foreground">
                  {comparison ? `${comparison.percentage_change >= 0 ? "+" : ""}${comparison.percentage_change}%` : "Baseline"}
                </h3>
                <p className="text-xs text-muted-foreground mt-1 truncate">
                  {comparison
                    ? `${comparison.direction === "increased" ? "+" : "-"}₹${Math.abs(comparison.absolute_difference).toLocaleString()} vs ${comparison.previous_month_label}`
                    : "First recorded month"}
                </p>
              </div>
            </div>

            {/* Health Score */}
            <div className="p-5 bg-card rounded-xl border border-border shadow-soft flex flex-col justify-between">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">Financial Health</span>
                <span className="p-2 rounded-lg bg-emerald-500/10 text-emerald-500">
                  <ShieldAlert className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-3">
                <div className="flex items-baseline gap-2">
                  <h3 className="text-2xl font-bold text-foreground">{summary?.health_score || 100}</h3>
                  <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                    / 100 ({summary?.health_rating || "Good"})
                  </span>
                </div>
                <div className="mt-2 w-full bg-secondary h-1.5 rounded-full overflow-hidden">
                  <div
                    className="bg-emerald-500 h-full rounded-full transition-all duration-500"
                    style={{ width: `${summary?.health_score || 100}%` }}
                  />
                </div>
              </div>
            </div>

            {/* Daily Average & Run-rate */}
            <div className="p-5 bg-card rounded-xl border border-border shadow-soft flex flex-col justify-between">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">Daily Average</span>
                <span className="p-2 rounded-lg bg-purple-500/10 text-purple-500">
                  <DollarSign className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-3">
                <h3 className="text-2xl font-bold text-foreground">
                  ₹{Math.round(currentMonth?.average_daily_expenditure || 0).toLocaleString()}
                </h3>
                <p className="text-xs text-muted-foreground mt-1">
                  {currentMonth?.is_partial_month ? `Day ${currentMonth.days_elapsed} of ${currentMonth.days_in_month}` : "Full monthly average"}
                </p>
              </div>
            </div>
          </div>

          {/* MoM Insight Banner */}
          {comparison?.explanation && (
            <div className="p-4 rounded-xl bg-card border border-primary/20 shadow-sm flex items-start gap-3">
              <div className="p-2 rounded-lg bg-primary/10 text-primary mt-0.5">
                <Sparkles className="w-4 h-4" />
              </div>
              <div className="flex-1 text-sm">
                <span className="font-semibold text-foreground">Monthly Change Analysis: </span>
                <span className="text-muted-foreground leading-relaxed">{comparison.explanation}</span>
              </div>
            </div>
          )}

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Historical Spending Trend */}
            <div className="lg:col-span-2 p-5 bg-card rounded-xl border border-border shadow-soft">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="font-semibold text-foreground text-sm">Monthly Expenditure Trend</h3>
                  <p className="text-xs text-muted-foreground">Multi-month actual expenditure trajectory</p>
                </div>
              </div>
              <div className="h-64 w-full">
                {summary?.monthly_trend && summary.monthly_trend.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={summary.monthly_trend} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                      <defs>
                        <linearGradient id="spendGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="hsl(224, 76%, 48%)" stopOpacity={0.4} />
                          <stop offset="95%" stopColor="hsl(224, 76%, 48%)" stopOpacity={0.0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
                      <XAxis dataKey="month_label" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                      <YAxis
                        tick={{ fontSize: 11 }}
                        stroke="hsl(var(--muted-foreground))"
                        tickFormatter={(v) => `₹${v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v}`}
                      />
                      <Tooltip
                        formatter={(val: number) => [`₹${val.toLocaleString()}`, "Expenditure"]}
                        contentStyle={{
                          backgroundColor: "hsl(var(--card))",
                          borderColor: "hsl(var(--border))",
                          borderRadius: "8px",
                          fontSize: "12px",
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="total_expenditure"
                        stroke="hsl(224, 76%, 48%)"
                        strokeWidth={2.5}
                        fillOpacity={1}
                        fill="url(#spendGrad)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-xs text-muted-foreground">
                    Upload documents to visualize monthly trajectory
                  </div>
                )}
              </div>
            </div>

            {/* Category Breakdown Donut */}
            <div className="p-5 bg-card rounded-xl border border-border shadow-soft flex flex-col justify-between">
              <div>
                <h3 className="font-semibold text-foreground text-sm">Category Allocation</h3>
                <p className="text-xs text-muted-foreground">Top spending categories for {currentDisplayMonth}</p>
              </div>

              <div className="h-48 w-full my-auto flex items-center justify-center">
                {currentMonth?.top_categories && currentMonth.top_categories.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={currentMonth.top_categories}
                        dataKey="amount"
                        nameKey="category"
                        cx="50%"
                        cy="50%"
                        innerRadius={45}
                        outerRadius={70}
                        paddingAngle={3}
                      >
                        {currentMonth.top_categories.map((_, index) => (
                          <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip
                        formatter={(v: number) => [`₹${v.toLocaleString()}`, "Spend"]}
                        contentStyle={{
                          backgroundColor: "hsl(var(--card))",
                          borderColor: "hsl(var(--border))",
                          borderRadius: "8px",
                          fontSize: "12px",
                        }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="text-xs text-muted-foreground">No category data</div>
                )}
              </div>

              {/* Legend list */}
              <div className="space-y-1.5 text-xs">
                {currentMonth?.top_categories?.slice(0, 4).map((c, i) => (
                  <div key={c.category} className="flex items-center justify-between text-muted-foreground">
                    <div className="flex items-center gap-1.5 truncate">
                      <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ backgroundColor: COLORS[i % COLORS.length] }} />
                      <span className="truncate">{c.category}</span>
                    </div>
                    <span className="font-medium text-foreground">{c.percentage}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Active Alerts Preview */}
          {alerts.length > 0 && (
            <div className="p-5 bg-card rounded-xl border border-border shadow-soft space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-semibold text-foreground text-sm flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 text-amber-500" />
                    Active Financial Deviations & Warnings
                  </h3>
                  <p className="text-xs text-muted-foreground">Detected patterns requiring your review</p>
                </div>
                <Button variant="outline" size="sm" onClick={() => setActiveTab("alerts")}>
                  View All ({alerts.length})
                </Button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {alerts.slice(0, 4).map((a) => (
                  <div
                    key={a.alert_id}
                    className={`p-3.5 rounded-lg border text-sm transition-all ${
                      a.severity === "critical"
                        ? "bg-destructive/5 border-destructive/20 text-foreground"
                        : a.severity === "warning"
                        ? "bg-amber-500/5 border-amber-500/20 text-foreground"
                        : "bg-card border-border text-foreground"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-semibold text-xs flex items-center gap-1.5">
                        {a.severity === "critical" ? (
                          <AlertCircle className="w-3.5 h-3.5 text-destructive" />
                        ) : a.severity === "warning" ? (
                          <AlertTriangle className="w-3.5 h-3.5 text-amber-500" />
                        ) : (
                          <Info className="w-3.5 h-3.5 text-primary" />
                        )}
                        {a.title}
                      </span>
                      {a.detected_amount && (
                        <span className="font-mono text-xs font-bold text-foreground">
                          ₹{a.detected_amount.toLocaleString()}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground mt-1.5 leading-relaxed">{a.description}</p>
                    <div className="mt-2 text-[11px] font-medium text-primary">
                      💡 {a.suggested_action}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </TabsContent>

        {/* -------------------------------------------------------------------------------- */}
        {/* TAB 2: MOM COMPARISON */}
        {/* -------------------------------------------------------------------------------- */}
        <TabsContent value="comparison" className="space-y-6">
          <div className="p-5 bg-card rounded-xl border border-border shadow-soft space-y-4">
            <div>
              <h3 className="font-semibold text-foreground text-sm">Month-over-Month Comparative Breakdown</h3>
              <p className="text-xs text-muted-foreground">
                Comparing {currentDisplayMonth} against historical benchmarks
              </p>
            </div>

            {comparison?.category_breakdown && comparison.category_breakdown.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="text-xs uppercase bg-muted text-muted-foreground border-b border-border">
                    <tr>
                      <th className="py-3 px-4">Category</th>
                      <th className="py-3 px-4">Current Spend</th>
                      <th className="py-3 px-4">Previous Spend</th>
                      <th className="py-3 px-4">Difference</th>
                      <th className="py-3 px-4">Change %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {comparison.category_breakdown.map((row) => (
                      <tr key={row.category} className="hover:bg-accent/30 transition-colors">
                        <td className="py-3 px-4 font-medium text-foreground">{row.category}</td>
                        <td className="py-3 px-4">₹{row.current_amount.toLocaleString()}</td>
                        <td className="py-3 px-4 text-muted-foreground">₹{row.previous_amount.toLocaleString()}</td>
                        <td
                          className={`py-3 px-4 font-semibold ${
                            row.absolute_change > 0 ? "text-amber-500" : row.absolute_change < 0 ? "text-emerald-500" : "text-muted-foreground"
                          }`}
                        >
                          {row.absolute_change > 0 ? "+" : ""}₹{row.absolute_change.toLocaleString()}
                        </td>
                        <td className="py-3 px-4">
                          <span
                            className={`px-2 py-0.5 rounded-full text-xs font-bold ${
                              row.percentage_change > 0
                                ? "bg-amber-500/10 text-amber-500"
                                : row.percentage_change < 0
                                ? "bg-emerald-500/10 text-emerald-500"
                                : "bg-muted text-muted-foreground"
                            }`}
                          >
                            {row.percentage_change > 0 ? "+" : ""}
                            {row.percentage_change}%
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="py-8 text-center text-sm text-muted-foreground">
                Insufficient multi-month history. Upload transactions across at least two months to view comparison.
              </div>
            )}
          </div>
        </TabsContent>

        {/* -------------------------------------------------------------------------------- */}
        {/* TAB 3: BUDGET MANAGEMENT */}
        {/* -------------------------------------------------------------------------------- */}
        <TabsContent value="budgets" className="space-y-6">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <div>
              <h3 className="text-base font-semibold text-foreground">Category Budgeting</h3>
              <p className="text-xs text-muted-foreground">
                Set monthly spending limits with automatic alerts at 70%, 90%, and 100%
              </p>
            </div>
            <Button onClick={handleOpenAddBudget} className="gradient-primary text-xs gap-1.5">
              <Plus className="w-3.5 h-3.5" /> Add Category Budget
            </Button>
          </div>

          {/* Budget Overview Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-4 bg-card rounded-xl border border-border shadow-soft">
              <span className="text-xs text-muted-foreground">Total Budgeted</span>
              <p className="text-xl font-bold text-foreground mt-1">₹{budgetTotals.budgeted.toLocaleString()}</p>
            </div>
            <div className="p-4 bg-card rounded-xl border border-border shadow-soft">
              <span className="text-xs text-muted-foreground">Actual Spent</span>
              <p className="text-xl font-bold text-foreground mt-1">₹{budgetTotals.spent.toLocaleString()}</p>
            </div>
            <div className="p-4 bg-card rounded-xl border border-border shadow-soft">
              <span className="text-xs text-muted-foreground">Overall Utilization</span>
              <p className="text-xl font-bold text-foreground mt-1">{budgetTotals.percentage}%</p>
            </div>
          </div>

          {/* Category Budgets Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {budgets.length === 0 ? (
              <div className="col-span-full py-12 text-center bg-card rounded-xl border border-border">
                <Wallet className="w-10 h-10 text-muted-foreground mx-auto mb-2 opacity-50" />
                <h4 className="font-semibold text-foreground">No Budgets Configured</h4>
                <p className="text-xs text-muted-foreground mt-1 max-w-sm mx-auto">
                  Click "Add Category Budget" to set up monthly limits for Utilities, Office Supplies, or Marketing.
                </p>
              </div>
            ) : (
              budgets.map((b) => (
                <div key={b.id} className="p-4 bg-card rounded-xl border border-border shadow-soft space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="font-semibold text-sm text-foreground">{b.category}</h4>
                      <span className="text-[11px] text-muted-foreground">{b.month || "Every Month"}</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => handleOpenEditBudget(b)}>
                        <Edit2 className="w-3.5 h-3.5 text-muted-foreground" />
                      </Button>
                      <Button variant="ghost" size="icon" className="h-7 w-7 text-destructive" onClick={() => handleDeleteBudget(b.id)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </Button>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="text-muted-foreground">Spent: ₹{b.spent.toLocaleString()}</span>
                      <span className="font-semibold text-foreground">Limit: ₹{b.monthly_limit.toLocaleString()}</span>
                    </div>
                    <div className="w-full bg-secondary h-2 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-300 ${
                          b.status === "exceeded"
                            ? "bg-destructive"
                            : b.status === "warning_90"
                            ? "bg-amber-500"
                            : b.status === "warning_70"
                            ? "bg-yellow-500"
                            : "bg-emerald-500"
                        }`}
                        style={{ width: `${Math.min(100, b.utilization_percentage)}%` }}
                      />
                    </div>
                    <div className="flex justify-between text-[11px] pt-0.5">
                      <span className="text-muted-foreground">
                        {b.remaining > 0 ? `₹${b.remaining.toLocaleString()} left` : "Budget exceeded"}
                      </span>
                      <span
                        className={`font-bold ${
                          b.status === "exceeded"
                            ? "text-destructive"
                            : b.status === "warning_90"
                            ? "text-amber-500"
                            : "text-foreground"
                        }`}
                      >
                        {b.utilization_percentage}%
                      </span>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </TabsContent>

        {/* -------------------------------------------------------------------------------- */}
        {/* TAB 4: ALERTS & ANOMALIES */}
        {/* -------------------------------------------------------------------------------- */}
        <TabsContent value="alerts" className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-foreground text-sm">Automated Deviation & Risk Detections</h3>
              <p className="text-xs text-muted-foreground">
                Evaluated deterministically against spending patterns and GST records
              </p>
            </div>
            <span className="text-xs font-semibold px-2 py-1 rounded bg-muted text-muted-foreground">
              {alerts.length} Total Alerts
            </span>
          </div>

          <div className="space-y-3">
            {alerts.length === 0 ? (
              <div className="p-8 text-center bg-card rounded-xl border border-border">
                <CheckCircle2 className="w-8 h-8 text-emerald-500 mx-auto mb-2" />
                <h4 className="font-semibold text-foreground">All Spending Normal</h4>
                <p className="text-xs text-muted-foreground mt-1">
                  No abnormal transactions, budget overruns, or duplicate payments detected.
                </p>
              </div>
            ) : (
              alerts.map((a) => (
                <div
                  key={a.alert_id}
                  className={`p-4 rounded-xl border transition-all ${
                    a.severity === "critical"
                      ? "bg-destructive/5 border-destructive/20"
                      : a.severity === "warning"
                      ? "bg-amber-500/5 border-amber-500/20"
                      : "bg-card border-border"
                  }`}
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {a.severity === "critical" ? (
                        <AlertCircle className="w-4 h-4 text-destructive flex-shrink-0" />
                      ) : a.severity === "warning" ? (
                        <AlertTriangle className="w-4 h-4 text-amber-500 flex-shrink-0" />
                      ) : (
                        <Info className="w-4 h-4 text-primary flex-shrink-0" />
                      )}
                      <h4 className="font-semibold text-sm text-foreground">{a.title}</h4>
                      <span
                        className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded ${
                          a.severity === "critical"
                            ? "bg-destructive/10 text-destructive"
                            : a.severity === "warning"
                            ? "bg-amber-500/10 text-amber-600"
                            : "bg-primary/10 text-primary"
                        }`}
                      >
                        {a.severity}
                      </span>
                    </div>
                    {a.detected_amount && (
                      <span className="font-mono text-sm font-bold text-foreground">
                        ₹{a.detected_amount.toLocaleString()}
                      </span>
                    )}
                  </div>

                  <p className="text-xs text-muted-foreground mt-2 leading-relaxed">{a.description}</p>

                  <div className="mt-3 pt-2.5 border-t border-border/50 flex flex-col sm:flex-row items-start sm:items-center justify-between text-xs gap-2">
                    <span className="text-primary font-medium">💡 Suggested Action: {a.suggested_action}</span>
                    <span className="text-[11px] text-muted-foreground font-mono">{a.detection_date}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </TabsContent>

        {/* -------------------------------------------------------------------------------- */}
        {/* TAB 5: NOTIFICATIONS CENTER */}
        {/* -------------------------------------------------------------------------------- */}
        <TabsContent value="notifications" className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Button
                variant={notifFilter === "all" ? "default" : "outline"}
                size="sm"
                className="text-xs"
                onClick={() => setNotifFilter("all")}
              >
                All Notifications
              </Button>
              <Button
                variant={notifFilter === "unread" ? "default" : "outline"}
                size="sm"
                className="text-xs"
                onClick={() => setNotifFilter("unread")}
              >
                Unread ({unreadCount})
              </Button>
            </div>
            {unreadCount > 0 && (
              <Button variant="ghost" size="sm" className="text-xs" onClick={() => markAllNotificationsRead()}>
                Mark all as read
              </Button>
            )}
          </div>

          <div className="space-y-2">
            {filteredNotifs.length === 0 ? (
              <div className="p-8 text-center bg-card rounded-xl border border-border text-xs text-muted-foreground">
                No notifications to display.
              </div>
            ) : (
              filteredNotifs.map((n) => (
                <div
                  key={n.id}
                  onClick={() => !n.read && markNotificationRead(n.id)}
                  className={`p-4 rounded-xl border transition-all cursor-pointer ${
                    !n.read ? "bg-card border-primary/30 shadow-sm" : "bg-card/60 border-border text-muted-foreground"
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-2.5">
                      <div className="mt-0.5 flex-shrink-0">
                        {n.severity === "critical" ? (
                          <AlertCircle className="w-4 h-4 text-destructive" />
                        ) : n.severity === "warning" ? (
                          <AlertTriangle className="w-4 h-4 text-amber-500" />
                        ) : (
                          <Info className="w-4 h-4 text-primary" />
                        )}
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <h4 className="font-semibold text-sm text-foreground">{n.title}</h4>
                          {!n.read && (
                            <span className="w-2 h-2 rounded-full bg-primary flex-shrink-0" />
                          )}
                        </div>
                        <p className="text-xs text-muted-foreground mt-1 leading-relaxed">{n.description}</p>
                        {n.suggested_action && (
                          <p className="text-[11px] text-primary font-medium mt-1.5">
                            💡 {n.suggested_action}
                          </p>
                        )}
                      </div>
                    </div>
                    <span className="text-[11px] text-muted-foreground whitespace-nowrap">
                      {n.created_at ? new Date(n.created_at).toLocaleDateString() : ""}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </TabsContent>

        {/* -------------------------------------------------------------------------------- */}
        {/* TAB 6: MONTHLY FINANCIAL REPORT */}
        {/* -------------------------------------------------------------------------------- */}
        <TabsContent value="report" className="space-y-6">
          <div className="p-6 bg-card rounded-xl border border-border shadow-soft space-y-6">
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-border pb-4">
              <div>
                <span className="text-xs uppercase tracking-wider font-semibold text-primary">Executive Report</span>
                <h2 className="text-xl font-bold text-foreground mt-0.5">
                  Monthly Financial Health Summary: {report?.month_label || currentDisplayMonth}
                </h2>
                <p className="text-xs text-muted-foreground">Deterministic financial audit generated for management</p>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  trackEvent("report_exported", { format: "pdf_print", month: report?.month || selectedMonth }, "user_behavior");
                  window.print();
                }}
                className="gap-1.5 text-xs"
              >
                <FileText className="w-3.5 h-3.5" /> Print / Save PDF
              </Button>
            </div>

            {/* Executive Summary Paragraph */}
            <div className="p-4 rounded-xl bg-muted/60 border border-border space-y-2">
              <span className="text-xs font-semibold text-foreground uppercase tracking-wider flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-primary" /> Executive Finding
              </span>
              <p className="text-sm text-foreground leading-relaxed">
                {report?.executive_summary || "Report calculations ready."}
              </p>
            </div>

            {/* Metrics Breakdown Table */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-center">
              <div className="p-3 rounded-lg bg-card border border-border">
                <span className="text-xs text-muted-foreground">Total Spend</span>
                <p className="text-lg font-bold text-foreground mt-0.5">
                  ₹{(report?.metrics?.total_expenditure || 0).toLocaleString()}
                </p>
              </div>
              <div className="p-3 rounded-lg bg-card border border-border">
                <span className="text-xs text-muted-foreground">Daily Average</span>
                <p className="text-lg font-bold text-foreground mt-0.5">
                  ₹{Math.round(report?.metrics?.average_daily_expenditure || 0).toLocaleString()}
                </p>
              </div>
              <div className="p-3 rounded-lg bg-card border border-border">
                <span className="text-xs text-muted-foreground">Health Score</span>
                <p className="text-lg font-bold text-emerald-500 mt-0.5">
                  {report?.health_score || 100}/100
                </p>
              </div>
              <div className="p-3 rounded-lg bg-card border border-border">
                <span className="text-xs text-muted-foreground">Recurring Share</span>
                <p className="text-lg font-bold text-foreground mt-0.5">
                  ₹{(report?.metrics?.recurring_expenditure || 0).toLocaleString()}
                </p>
              </div>
            </div>

            {/* Top 5 Categories & Merchants */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
                  Top 5 Expenditure Categories
                </h4>
                <div className="space-y-2">
                  {report?.top_categories?.map((c) => (
                    <div key={c.category} className="flex justify-between items-center text-xs p-2 rounded bg-muted/40">
                      <span className="font-medium text-foreground">{c.category}</span>
                      <span className="font-bold text-foreground">₹{c.amount.toLocaleString()} ({c.percentage}%)</span>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
                  Top 5 Payees / Merchants
                </h4>
                <div className="space-y-2">
                  {report?.top_merchants?.map((m) => (
                    <div key={m.merchant} className="flex justify-between items-center text-xs p-2 rounded bg-muted/40">
                      <span className="font-medium text-foreground">{m.merchant}</span>
                      <span className="font-bold text-foreground">₹{m.amount.toLocaleString()}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Actionable Suggestions */}
            {report?.actionable_suggestions && report.actionable_suggestions.length > 0 && (
              <div className="pt-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-3">
                  Strategic Action Items
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {report.actionable_suggestions.map((s, idx) => (
                    <div key={idx} className="p-3.5 rounded-lg border border-border bg-card text-xs">
                      <span className="font-semibold text-foreground flex items-center gap-1.5 mb-1">
                        <CheckCircle2 className="w-3.5 h-3.5 text-primary" /> {s.title}
                      </span>
                      <p className="text-muted-foreground leading-relaxed">{s.action}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </TabsContent>
      </Tabs>

      {/* Add / Edit Budget Modal */}
      <BudgetModal
        isOpen={isBudgetModalOpen}
        onClose={() => setIsBudgetModalOpen(false)}
        editingBudget={editingBudget}
        targetMonth={selectedMonth}
      />
    </div>
  );
};

export default Insights;

