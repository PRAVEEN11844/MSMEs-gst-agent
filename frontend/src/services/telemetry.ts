/**
 * FinSight Frontend Telemetry & Observability Service
 * Privacy-first, allowlisted, batched, failure-tolerant telemetry dispatcher.
 */
import { apiUrl } from "@/lib/api";

// Allowlisted events matching the backend catalogue
export const ALLOWLISTED_EVENTS = new Set([
  "page_viewed",
  "document_upload_started",
  "document_upload_completed",
  "document_upload_failed",
  "ai_chat_message_sent",
  "ai_chat_response_received",
  "ai_chat_request_failed",
  "gst_invoice_uploaded",
  "gst_extraction_failed",
  "insights_viewed",
  "budget_created",
  "budget_updated",
  "budget_deleted",
  "alert_viewed",
  "notification_opened",
  "report_exported",
  "reminder_created",
  "api_request_completed",
  "api_request_failed",
  "dependency_latency",
  "frontend_error",
]);

// Forbidden property keywords (never send financial, personal, or credential data)
const FORBIDDEN_KEYS = new Set([
  "password",
  "token",
  "pan",
  "gstin",
  "amount",
  "merchant",
  "vendor",
  "invoice",
  "prompt",
  "message",
  "chat",
  "email",
  "phone",
  "account",
  "authorization",
  "credit_card",
  "raw_text",
  "image",
  "file_content",
]);

const CONSENT_STORAGE_KEY = "finsight_telemetry_consent";
const ANON_ID_STORAGE_KEY = "finsight_anon_id";
const SESS_ID_STORAGE_KEY = "finsight_sess_id";

export interface TelemetryEvent {
  event_name: string;
  category?: string;
  session_id: string;
  anonymous_id?: string;
  user_id?: string;
  timestamp: string;
  properties?: Record<string, any>;
}

class TelemetryService {
  private queue: TelemetryEvent[] = [];
  private flushTimer: any = null;
  private anonymousId: string;
  private sessionId: string;
  private rateLimitWindowStart = Date.now();
  private eventsInWindow = 0;
  private readonly MAX_EVENTS_PER_MINUTE = 100;

  constructor() {
    this.anonymousId = this.initAnonymousId();
    this.sessionId = this.initSessionId();
    this.startFlushInterval();

    // Flush on page unload via sendBeacon
    if (typeof window !== "undefined") {
      window.addEventListener("visibilitychange", () => {
        if (document.visibilityState === "hidden") {
          this.flush(true);
        }
      });
      window.addEventListener("beforeunload", () => {
        this.flush(true);
      });
    }
  }

  private initAnonymousId(): string {
    if (typeof window === "undefined") return "server";
    try {
      let id = localStorage.getItem(ANON_ID_STORAGE_KEY);
      if (!id) {
        id = "anon_" + Math.random().toString(36).substring(2, 12) + "_" + Date.now().toString(36);
        localStorage.setItem(ANON_ID_STORAGE_KEY, id);
      }
      return id;
    } catch {
      return "anon_fallback";
    }
  }

  private initSessionId(): string {
    if (typeof window === "undefined") return "sess_default";
    try {
      let sess = sessionStorage.getItem(SESS_ID_STORAGE_KEY);
      if (!sess) {
        sess = "sess_" + Math.random().toString(36).substring(2, 10) + "_" + Date.now().toString(36);
        sessionStorage.setItem(SESS_ID_STORAGE_KEY, sess);
      }
      return sess;
    } catch {
      return "sess_fallback";
    }
  }

  public getConsent(): boolean | null {
    if (typeof window === "undefined") return true;
    try {
      const val = localStorage.getItem(CONSENT_STORAGE_KEY);
      if (val === "true") return true;
      if (val === "false") return false;
      return null; // Not decided yet
    } catch {
      return false;
    }
  }

  public setConsent(allowed: boolean): void {
    if (typeof window === "undefined") return;
    try {
      localStorage.setItem(CONSENT_STORAGE_KEY, allowed ? "true" : "false");
      if (!allowed) {
        this.queue = []; // Discard any pending optional product events
      }
    } catch {
      // Storage unavailable
    }
  }

  public sanitizeProperties(props?: Record<string, any>): Record<string, any> {
    if (!props || typeof props !== "object") return {};
    const sanitized: Record<string, any> = {};

    for (const [key, val] of Object.entries(props)) {
      const kLower = key.toLowerCase().trim();
      if ([...FORBIDDEN_KEYS].some((bad) => kLower.includes(bad))) {
        continue; // Scrub forbidden key
      }

      if (typeof val === "number" || typeof val === "boolean") {
        sanitized[key] = val;
      } else if (typeof val === "string") {
        // Redact email or token patterns from strings, truncate
        const safeStr = val
          .replace(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g, "[REDACTED_EMAIL]")
          .substring(0, 150);
        sanitized[key] = safeStr;
      } else if (Array.isArray(val)) {
        sanitized[key] = val.slice(0, 5).map((x) => (typeof x === "string" ? x.substring(0, 50) : x));
      }
    }

    return sanitized;
  }

  public trackEvent(
    eventName: string,
    properties: Record<string, any> = {},
    category: string = "user_behavior",
    userId?: string
  ): void {
    try {
      // Check allowlist
      if (!ALLOWLISTED_EVENTS.has(eventName)) {
        console.warn(`[Telemetry] Discarding unallowlisted event: ${eventName}`);
        return;
      }

      // Respect user privacy consent (exempt only essential technical error reports)
      if (category !== "error" && this.getConsent() === false) {
        return;
      }

      // Client-side rate limiting
      const now = Date.now();
      if (now - this.rateLimitWindowStart > 60000) {
        this.rateLimitWindowStart = now;
        this.eventsInWindow = 0;
      }
      if (this.eventsInWindow >= this.MAX_EVENTS_PER_MINUTE) {
        return; // Exceeded client rate cap
      }
      this.eventsInWindow++;

      const eventPayload: TelemetryEvent = {
        event_name: eventName,
        category,
        session_id: this.sessionId,
        anonymous_id: this.anonymousId,
        user_id: userId,
        timestamp: new Date().toISOString(),
        properties: this.sanitizeProperties(properties),
      };

      this.queue.push(eventPayload);

      // Flush early if queue reaches batch size
      if (this.queue.length >= 10) {
        this.flush();
      }
    } catch (err) {
      // Failure isolation: telemetry errors must never crash the UI
      console.warn("[Telemetry] trackEvent failed quietly:", err);
    }
  }

  public trackFrontendError(error: Error | string, context: Record<string, any> = {}): void {
    const errorMsg = typeof error === "string" ? error : error?.message || "Unknown Frontend Error";
    const errorType = typeof error !== "string" && error?.name ? error.name : "RuntimeError";

    this.trackEvent(
      "frontend_error",
      {
        error_type: errorType,
        error_summary: errorMsg.substring(0, 100),
        ...context,
      },
      "error"
    );
  }

  private startFlushInterval(): void {
    if (typeof window === "undefined") return;
    this.flushTimer = setInterval(() => {
      this.flush();
    }, 5000);
  }

  public async flush(useBeacon: boolean = false): Promise<void> {
    if (this.queue.length === 0) return;

    const batch = this.queue.splice(0, 25);
    const payload = JSON.stringify({ events: batch });

    try {
      if (useBeacon && typeof navigator !== "undefined" && navigator.sendBeacon) {
        const blob = new Blob([payload], { type: "application/json" });
        navigator.sendBeacon(apiUrl("/api/telemetry/events"), blob);
        return;
      }

      const res = await fetch(apiUrl("/api/telemetry/events"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload,
        keepalive: true,
      });

      if (!res.ok) {
        // If server failed, put batch back (capped to avoid memory leak)
        if (this.queue.length < 50) {
          this.queue.unshift(...batch);
        }
      }
    } catch {
      // Isolated network failure - put back if queue is small
      if (this.queue.length < 50) {
        this.queue.unshift(...batch);
      }
    }
  }
}

export const telemetry = new TelemetryService();

