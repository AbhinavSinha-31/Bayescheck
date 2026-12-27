import { lazy } from "react";
import { Route, Routes } from "react-router";

import { AppShell } from "@/components/layout/AppShell";
import { Dashboard } from "@/pages/Dashboard";
import { Documentation } from "@/pages/Documentation";
import { NotFound } from "@/pages/NotFound";
import { PlannedModule } from "@/pages/PlannedModule";
import { PAGES } from "@/utils/navigation";

// Loaded on demand: it is the only page that needs the form libraries.
const Settings = lazy(() => import("@/pages/Settings").then((m) => ({ default: m.Settings })));

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Dashboard />} />
        <Route path="documentation" element={<Documentation />} />
        <Route path="settings" element={<Settings />} />
        {PAGES.filter((page) => page.moduleId).map((page) => (
          <Route key={page.path} path={page.path} element={<PlannedModule page={page} />} />
        ))}
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
