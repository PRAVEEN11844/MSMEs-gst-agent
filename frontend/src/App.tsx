import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AuthProvider } from "@/contexts/AuthContext";
import { TelemetryProvider } from "@/contexts/TelemetryContext";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { TelemetryConsentBanner } from "@/components/TelemetryConsentBanner";
import { AdminTelemetryRoute } from "@/components/AdminTelemetryRoute";
import Layout from "./components/Layout";
import LoginPage from "./pages/LoginPage";
import Index from "./pages/Index";
import Dashboard from "./pages/Dashboard";
import Transactions from "./pages/Transactions";
import Chat from "./pages/Chat";
import Analytics from "./pages/Analytics";
import Reminders from "./pages/Reminders";
import SettingsPage from "./pages/SettingsPage";
import NotFound from "./pages/NotFound";
import GSTDashboard from "./components/GSTDashboard";
import Insights from "./pages/Insights";
import { AdminTelemetry } from "./pages/AdminTelemetry";

const queryClient = new QueryClient();

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <Toaster />
      <Sonner />
      <BrowserRouter>
        <AuthProvider>
          <TelemetryProvider>
            <Routes>
              {/* Public */}
              <Route path="/login" element={<LoginPage />} />

              {/* Protected — ProtectedRoute guards, Layout renders sidebar/nav */}
              <Route element={<ProtectedRoute />}>
                <Route element={<Layout />}>
                  <Route path="/" element={<Index />} />
                  <Route path="/dashboard" element={<Dashboard />} />
                  <Route path="/transactions" element={<Transactions />} />
                  <Route path="/chat" element={<Chat />} />
                  <Route path="/analytics" element={<Analytics />} />
                  <Route path="/insights" element={<Insights />} />
                  <Route path="/reminders" element={<Reminders />} />
                  <Route path="/settings" element={<SettingsPage />} />
                  <Route path="/gst-portal" element={<GSTDashboard />} />
                  {/* Admin-only Telemetry Dashboard — route-level + server-level protection */}
                  <Route
                    path="/admin/telemetry"
                    element={
                      <AdminTelemetryRoute>
                        <AdminTelemetry />
                      </AdminTelemetryRoute>
                    }
                  />
                </Route>
              </Route>

              <Route path="*" element={<NotFound />} />
            </Routes>
            <TelemetryConsentBanner />
          </TelemetryProvider>
        </AuthProvider>
      </BrowserRouter>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
