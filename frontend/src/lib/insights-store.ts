import { useSyncExternalStore, useCallback } from "react";
import { telemetry } from "@/services/telemetry";
import { apiUrl } from "@/lib/api";

// ==========================================
// Types
// ==========================================

export interface CategorySpend {
  category: string;
  amount: number;
  percentage: number;
}

export interface MerchantSpend {
  merchant: string;
  amount: number;
  count: number;
  percentage: number;
}

export interface MonthSummary {
  month: string;
  month_label: string;
  total_expenditure: number;
  total_income: number | null;
  net_cash_flow: number | null;
  average_daily_expenditure: number;
  transaction_count: number;
  recurring_expenditure: number;
  top_categories: CategorySpend[];
  top_merchants: MerchantSpend[];
  category_percentages: Record<string, number>;
  days_in_month: number;
  days_elapsed: number;
  is_partial_month: boolean;
}

export interface MoMComparison {
  previous_month: string;
  previous_month_label: string;
  previous_expenditure: number;
  current_expenditure: number;
  absolute_difference: number;
  percentage_change: number;
  direction: "increased" | "decreased" | "unchanged";
  largest_increase_category: { category: string; absolute_change: number } | null;
  largest_increase_merchant: { merchant: string; absolute_change: number } | null;
  explanation: string;
  is_partial_comparison: boolean;
  category_breakdown?: Array<{
    category: string;
    current_amount: number;
    previous_amount: number;
    absolute_change: number;
    percentage_change: number;
  }>;
}

export interface FinancialAlert {
  alert_id: string;
  rule_code: string;
  title: string;
  description: string;
  detected_amount?: number;
  previous_amount?: number;
  deviation_percentage?: number;
  affected_category?: string;
  affected_merchant?: string;
  severity: "info" | "warning" | "critical";
  suggested_action: string;
  detection_date: string;
  created_at: string;
}

export interface CategoryBudget {
  id: string;
  category: string;
  monthly_limit: number;
  month: string;
  alert_thresholds: number[];
  spent: number;
  remaining: number;
  utilization_percentage: number;
  status: "safe" | "warning_70" | "warning_90" | "exceeded";
  notes?: string;
}

export interface AppNotification {
  id: string;
  title: string;
  description: string;
  notification_type: string;
  severity: "info" | "warning" | "critical";
  read: boolean;
  created_at: string;
  suggested_action?: string;
  detected_amount?: number;
}

export interface MonthlyHealthReport {
  report_id: string;
  generated_at: string;
  month: string;
  month_label: string;
  health_score: number;
  score_rating: string;
  executive_summary: string;
  metrics: {
    total_expenditure: number;
    total_income: number | null;
    net_cash_flow: number | null;
    average_daily_expenditure: number;
    transaction_count: number;
    recurring_expenditure: number;
    is_partial_month: boolean;
  };
  top_categories: CategorySpend[];
  top_merchants: MerchantSpend[];
  comparison?: MoMComparison;
  actionable_suggestions: Array<{ title: string; category: string; action: string }>;
  anomalies_and_alerts: FinancialAlert[];
}

export interface InsightsSummary {
  current_month: string;
  current_month_label: string;
  total_expenditure: number;
  total_income: number | null;
  net_cash_flow: number | null;
  average_daily_expenditure: number;
  transaction_count: number;
  health_score: number;
  health_rating: string;
  health_reasons: string[];
  mom_comparison?: MoMComparison;
  top_categories: CategorySpend[];
  active_alerts_count: number;
  unread_notifications_count: number;
  budget_utilization: {
    total_budgeted: number;
    total_spent: number;
    percentage: number;
    exceeded_count: number;
  };
  monthly_trend: Array<{
    month: string;
    month_label: string;
    total_expenditure: number;
    total_income: number | null;
    net_cash_flow: number | null;
    transaction_count: number;
  }>;
}

// ==========================================
// In-Memory Reactive Store State
// ==========================================

interface InsightsStoreState {
  summary: InsightsSummary | null;
  currentMonth: MonthSummary | null;
  comparison: MoMComparison | null;
  availableMonths: string[];
  selectedMonth: string;
  alerts: FinancialAlert[];
  budgets: CategoryBudget[];
  budgetTotals: { budgeted: number; spent: number; percentage: number };
  notifications: AppNotification[];
  unreadCount: number;
  report: MonthlyHealthReport | null;
  isLoading: boolean;
  error: string | null;
}

let state: InsightsStoreState = {
  summary: null,
  currentMonth: null,
  comparison: null,
  availableMonths: [],
  selectedMonth: "",
  alerts: [],
  budgets: [],
  budgetTotals: { budgeted: 0, spent: 0, percentage: 0 },
  notifications: [],
  unreadCount: 0,
  report: null,
  isLoading: false,
  error: null,
};

const listeners = new Set<() => void>();
function emit() {
  listeners.forEach((l) => l());
}
function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
function getSnapshot() {
  return state;
}

// ==========================================
// API Actions
// ==========================================

export async function fetchInsightsSummary() {
  state = { ...state, isLoading: true, error: null };
  emit();
  try {
    const res = await fetch(apiUrl("/api/insights/summary"));
    const json = await res.json();
    if (json.success && json.data) {
      state = {
        ...state,
        summary: json.data,
        unreadCount: json.data.unread_notifications_count || 0,
        selectedMonth: state.selectedMonth || json.data.current_month,
        isLoading: false,
      };
    } else {
      state = { ...state, isLoading: false, error: json.error || "Failed to load insights summary" };
    }
  } catch (err: any) {
    state = { ...state, isLoading: false, error: err.message };
  }
  emit();
}

export async function fetchMonthlyInsights(month?: string) {
  try {
    const url = month ? apiUrl(`/api/insights/monthly?month=${month}`) : apiUrl("/api/insights/monthly");
    const res = await fetch(url);
    const json = await res.json();
    if (json.success && json.data) {
      state = {
        ...state,
        currentMonth: json.data.current,
        comparison: json.data.comparison,
        availableMonths: json.data.available_months || [],
        selectedMonth: json.data.selected_month,
      };
      emit();
    }
  } catch (err) {
    console.error("[InsightsStore] fetchMonthlyInsights error:", err);
  }
}

export async function fetchAlerts() {
  try {
    const res = await fetch(apiUrl("/api/insights/alerts"));
    const json = await res.json();
    if (json.success && json.data) {
      state = { ...state, alerts: json.data.alerts || [] };
      emit();
    }
  } catch (err) {
    console.error("[InsightsStore] fetchAlerts error:", err);
  }
}

export async function fetchBudgets(month?: string) {
  try {
    const url = month ? apiUrl(`/api/budgets?month=${month}`) : apiUrl("/api/budgets");
    const res = await fetch(url);
    const json = await res.json();
    if (json.success && json.data) {
      state = {
        ...state,
        budgets: json.data.items || [],
        budgetTotals: {
          budgeted: json.data.total_budgeted || 0,
          spent: json.data.total_spent || 0,
          percentage: json.data.overall_utilization_percentage || 0,
        },
      };
      emit();
    }
  } catch (err) {
    console.error("[InsightsStore] fetchBudgets error:", err);
  }
}

export async function saveBudget(budget: { category: string; monthly_limit: number; month?: string; notes?: string }) {
  const res = await fetch(apiUrl("/api/budgets"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(budget),
  });
  const json = await res.json();
  if (json.success) {
    await fetchBudgets(budget.month);
    telemetry.trackEvent("budget_created", { category: budget.category }, "user_behavior");
    return json.data;
  }
  throw new Error(json.error || "Failed to save budget");
}

export async function deleteBudget(id: string, month?: string) {
  const res = await fetch(apiUrl(`/api/budgets/${id}`), { method: "DELETE" });
  const json = await res.json();
  if (json.success) {
    await fetchBudgets(month);
    telemetry.trackEvent("budget_deleted", {}, "user_behavior");
    return true;
  }
  throw new Error(json.error || "Failed to delete budget");
}

export async function fetchNotifications(unreadOnly = false) {
  try {
    const res = await fetch(apiUrl(`/api/notifications?unread_only=${unreadOnly}`));
    const json = await res.json();
    if (json.success && json.data) {
      const notifs = json.data.notifications || [];
      const unread = notifs.filter((n: AppNotification) => !n.read).length;
      state = { ...state, notifications: notifs, unreadCount: unread };
      emit();
    }
  } catch (err) {
    console.error("[InsightsStore] fetchNotifications error:", err);
  }
}

export async function markNotificationRead(id: string) {
  try {
    const res = await fetch(apiUrl(`/api/notifications/${id}/read`), { method: "PATCH" });
    const json = await res.json();
    if (json.success) {
      const updated = state.notifications.map((n) => (n.id === id ? { ...n, read: true } : n));
      const unread = updated.filter((n) => !n.read).length;
      state = { ...state, notifications: updated, unreadCount: unread };
      emit();
      telemetry.trackEvent("notification_opened", {}, "user_behavior");
    }
  } catch (err) {
    console.error("[InsightsStore] markNotificationRead error:", err);
  }
}

export async function markAllNotificationsRead() {
  try {
    const res = await fetch(apiUrl("/api/notifications/read-all"), { method: "POST" });
    const json = await res.json();
    if (json.success) {
      const updated = state.notifications.map((n) => ({ ...n, read: true }));
      state = { ...state, notifications: updated, unreadCount: 0 };
      emit();
    }
  } catch (err) {
    console.error("[InsightsStore] markAllNotificationsRead error:", err);
  }
}

export async function fetchMonthlyReport(month?: string) {
  try {
    const url = month ? apiUrl(`/api/reports/monthly?month=${month}`) : apiUrl("/api/reports/monthly");
    const res = await fetch(url);
    const json = await res.json();
    if (json.success && json.data) {
      state = { ...state, report: json.data };
      emit();
    }
  } catch (err) {
    console.error("[InsightsStore] fetchMonthlyReport error:", err);
  }
}

// ==========================================
// Custom React Hook
// ==========================================

export function useInsightsStore() {
  const snapshot = useSyncExternalStore(subscribe, getSnapshot);

  const setSelectedMonth = useCallback((m: string) => {
    state = { ...state, selectedMonth: m };
    emit();
    fetchMonthlyInsights(m);
    fetchBudgets(m);
    fetchMonthlyReport(m);
  }, []);

  return {
    ...snapshot,
    fetchInsightsSummary,
    fetchMonthlyInsights,
    fetchAlerts,
    fetchBudgets,
    saveBudget,
    deleteBudget,
    fetchNotifications,
    markNotificationRead,
    markAllNotificationsRead,
    fetchMonthlyReport,
    setSelectedMonth,
  };
}

