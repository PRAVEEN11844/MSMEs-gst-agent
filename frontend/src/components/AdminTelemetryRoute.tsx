import React, { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { ShieldAlert, Loader2, ArrowLeft } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { Button } from "./ui/button";
import { apiUrl } from "@/lib/api";

interface AdminTelemetryRouteProps {
  children: React.ReactNode;
}

export const AdminTelemetryRoute: React.FC<AdminTelemetryRouteProps> = ({ children }) => {
  const { user } = useAuth();
  const [isAdmin, setIsAdmin] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;

    const verifyAdmin = async () => {
      if (!user) {
        if (isMounted) {
          setIsAdmin(false);
          setLoading(false);
        }
        return;
      }

      try {
        const token = await user.getIdToken();
        const res = await fetch(apiUrl("/api/admin/telemetry/auth-check"), {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        if (isMounted) {
          if (res.ok) {
            const data = await res.json();
            setIsAdmin(data.authorized === true);
          } else {
            setIsAdmin(false);
          }
        }
      } catch (err) {
        if (isMounted) setIsAdmin(false);
      } finally {
        if (isMounted) setLoading(false);
      }
    };

    verifyAdmin();

    return () => {
      isMounted = false;
    };
  }, [user]);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-3">
        <Loader2 className="w-8 h-8 animate-spin text-primary" />
        <p className="text-sm text-muted-foreground">Verifying administrator authorization...</p>
      </div>
    );
  }

  if (!isAdmin) {
    return (
      <div className="max-w-md mx-auto my-20 p-6 rounded-2xl border border-destructive/20 bg-destructive/5 text-center space-y-4">
        <div className="w-12 h-12 rounded-full bg-destructive/10 text-destructive flex items-center justify-center mx-auto">
          <ShieldAlert className="w-6 h-6" />
        </div>
        <h2 className="text-xl font-bold text-foreground">Access Restricted</h2>
        <p className="text-sm text-muted-foreground">
          You do not have administrator permissions to view system observability and user telemetry. Please sign in with an authorized administrator account.
        </p>
        <div className="pt-2">
          <Button variant="outline" onClick={() => window.location.href = "/"}>
            <ArrowLeft className="w-4 h-4 mr-2" /> Return to Dashboard
          </Button>
        </div>
      </div>
    );
  }

  return <>{children}</>;
};

