import React, { createContext, useContext, useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { telemetry } from "../services/telemetry";
import { useAuth } from "./AuthContext";

interface TelemetryContextType {
  consent: boolean | null;
  setConsent: (allowed: boolean) => void;
  trackEvent: (eventName: string, properties?: Record<string, any>, category?: string) => void;
  trackAction: (actionName: string, metadata?: Record<string, any>) => void;
}

const TelemetryContext = createContext<TelemetryContextType>({
  consent: null,
  setConsent: () => {},
  trackEvent: () => {},
  trackAction: () => {},
});

export const TelemetryProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [consent, setConsentState] = useState<boolean | null>(() => telemetry.getConsent());
  const location = useLocation();
  const { user } = useAuth();

  const setConsent = (allowed: boolean) => {
    telemetry.setConsent(allowed);
    setConsentState(allowed);
  };

  const trackEvent = (eventName: string, properties: Record<string, any> = {}, category: string = "user_behavior") => {
    telemetry.trackEvent(eventName, properties, category, user?.uid);
  };

  const trackAction = (actionName: string, metadata: Record<string, any> = {}) => {
    trackEvent(actionName, metadata, "user_behavior");
  };

  // Automatically track page_viewed on location change
  useEffect(() => {
    trackEvent(
      "page_viewed",
      {
        path: location.pathname,
        page: location.pathname === "/" ? "upload" : location.pathname.replace("/", ""),
      },
      "user_behavior"
    );
  }, [location.pathname]);

  // Global frontend window error boundary listener
  useEffect(() => {
    const handleGlobalError = (event: ErrorEvent) => {
      telemetry.trackFrontendError(event.error || event.message, {
        filename: event.filename ? event.filename.split("/").pop() : "unknown",
        lineno: event.lineno,
      });
    };

    const handleUnhandledRejection = (event: PromiseRejectionEvent) => {
      telemetry.trackFrontendError(event.reason || "UnhandledPromiseRejection", {
        type: "promise_rejection",
      });
    };

    window.addEventListener("error", handleGlobalError);
    window.addEventListener("unhandledrejection", handleUnhandledRejection);

    return () => {
      window.removeEventListener("error", handleGlobalError);
      window.removeEventListener("unhandledrejection", handleUnhandledRejection);
    };
  }, []);

  return (
    <TelemetryContext.Provider value={{ consent, setConsent, trackEvent, trackAction }}>
      {children}
    </TelemetryContext.Provider>
  );
};

export const useTelemetry = () => useContext(TelemetryContext);

