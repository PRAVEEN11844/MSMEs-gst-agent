import React from "react";
import { ShieldCheck, X } from "lucide-react";
import { useTelemetry } from "../hooks/useTelemetry";
import { Button } from "./ui/button";

export const TelemetryConsentBanner: React.FC = () => {
  const { consent, setConsent } = useTelemetry();

  // If the user already decided, don't show the banner
  if (consent !== null) {
    return null;
  }

  return (
    <div className="fixed bottom-4 left-4 right-4 md:left-8 md:right-auto md:max-w-md z-50 p-4 rounded-xl border border-border bg-card/95 backdrop-blur-md shadow-elevated transition-all animate-in fade-in slide-in-from-bottom-4">
      <div className="flex items-start gap-3">
        <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center flex-shrink-0 text-primary mt-0.5">
          <ShieldCheck className="w-5 h-5" />
        </div>
        <div className="flex-1 text-sm space-y-1">
          <div className="flex items-center justify-between">
            <h4 className="font-semibold text-foreground text-sm">Privacy & Observability</h4>
            <button
              onClick={() => setConsent(false)}
              className="text-muted-foreground hover:text-foreground transition-colors"
              aria-label="Close"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <p className="text-xs text-muted-foreground leading-relaxed">
            FinSight collects anonymized feature usage to enhance MSME performance. We{" "}
            <strong>never</strong> collect financial figures, PAN/GSTIN, or invoice details.
          </p>
          <div className="flex items-center gap-2 pt-2">
            <Button
              size="sm"
              onClick={() => setConsent(true)}
              className="h-7 text-xs px-3"
            >
              Accept Analytics
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setConsent(false)}
              className="h-7 text-xs px-3"
            >
              Essential Only
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};

