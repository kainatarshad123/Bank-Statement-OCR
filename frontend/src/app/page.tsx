"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { DashboardShell } from "@/components/dashboard-shell";
import {
  getCurrentUser,
  type AuthenticatedUser,
} from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function verifySession(): Promise<void> {
      try {
        const response = await getCurrentUser();

        if (!cancelled) {
          setUser(response.user);
        }
      } catch {
        if (!cancelled) {
          router.replace("/login");
        }
      } finally {
        if (!cancelled) {
          setCheckingSession(false);
        }
      }
    }

    void verifySession();

    return () => {
      cancelled = true;
    };
  }, [router]);

  if (checkingSession || user === null) {
    return (
      <main
        style={{
          minHeight: "100dvh",
          display: "grid",
          placeItems: "center",
          background: "#f5f6f1",
          color: "#0b4f4a",
          fontFamily: "inherit",
        }}
      >
        <span>Checking secure session…</span>
      </main>
    );
  }

  return <DashboardShell user={user} />;
}
