import { useQueryClient } from "@tanstack/react-query";
import { Info, TriangleAlert } from "lucide-react";
import { Suspense, useEffect, useRef } from "react";
import { Outlet, useLocation } from "react-router";

import { Brand, SidebarContent } from "@/components/layout/Sidebar";
import { TopBar } from "@/components/layout/TopBar";
import { Button } from "@/components/ui/button";
import { HEALTH_KEY, useConnection } from "@/hooks/useApi";
import { REPOSITORY_URL } from "@/utils/config";
import { findPage } from "@/utils/navigation";

function DemoBanner() {
  return (
    <div role="status" className="flex flex-wrap items-center gap-3 border-b bg-card px-4 py-2.5 sm:px-6">
      <Info aria-hidden className="size-4 shrink-0 text-accent-foreground" />
      <p className="min-w-52 flex-1">
        This public demo has no backend connected. You can look around, but datasets work only when
        you run BayesCheck on your own computer.
      </p>
      {REPOSITORY_URL && (
        <a
          href={REPOSITORY_URL}
          target="_blank"
          rel="noreferrer"
          className="font-medium text-accent-foreground hover:underline"
        >
          Get it on GitHub
        </a>
      )}
    </div>
  );
}

function ConnectionBanner() {
  const { state, message, isChecking, check } = useConnection();
  if (state === "none") return <DemoBanner />;
  if (state !== "offline" && state !== "degraded") return null;
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 border-b bg-card px-4 py-2.5 sm:px-6">
      <TriangleAlert aria-hidden className="size-4 shrink-0 text-warning" />
      <p className="min-w-52 flex-1">{message}</p>
      <Button variant="outline" size="sm" onClick={check} disabled={isChecking}>
        {isChecking ? "Checking" : "Check again"}
      </Button>
    </div>
  );
}

export function AppShell() {
  const { pathname } = useLocation();
  const page = findPage(pathname);
  const { state } = useConnection();
  const queryClient = useQueryClient();
  const wasDown = useRef(false);

  useEffect(() => {
    document.title = `${page?.label ?? "Page not found"} · BayesCheck`;
    window.scrollTo(0, 0);
  }, [page, pathname]);

  // When the API comes back, reload what failed while it was away.
  useEffect(() => {
    if (state === "offline" || state === "degraded") wasDown.current = true;
    if (state === "connected" && wasDown.current) {
      wasDown.current = false;
      void queryClient.invalidateQueries({ predicate: ({ queryKey }) => queryKey[0] !== HEALTH_KEY });
    }
  }, [state, queryClient]);

  return (
    <div className="flex min-h-dvh">
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-card px-3 py-2 font-medium focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Skip to content
      </a>
      <aside className="sticky top-0 hidden h-dvh w-72 shrink-0 flex-col overflow-y-auto border-r bg-card lg:flex">
        <div className="flex h-14 shrink-0 items-center border-b px-5">
          <Brand />
        </div>
        <SidebarContent />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar page={page} />
        <ConnectionBanner />
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-4 py-7 outline-none sm:px-8">
          <Suspense fallback={<p className="text-muted-foreground">Loading page</p>}>
            <Outlet />
          </Suspense>
        </main>
      </div>
    </div>
  );
}
