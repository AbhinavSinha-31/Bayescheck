import { ExternalLink } from "lucide-react";
import { NavLink } from "react-router";

import { StatusDot, type Tone } from "@/components/shared/StatusDot";
import { useConnection, useSystemInfo, type ConnectionState } from "@/hooks/useApi";
import { cn } from "@/utils/cn";
import { APP_VERSION, REPOSITORY_URL } from "@/utils/config";
import { PAGES, whyUnavailable } from "@/utils/navigation";

const connectionLabels: Record<ConnectionState, { label: string; tone: Tone }> = {
  checking: { label: "Checking", tone: "neutral" },
  connected: { label: "Connected", tone: "success" },
  degraded: { label: "Storage or server fault", tone: "warning" },
  offline: { label: "Not reachable", tone: "error" },
  none: { label: "Not connected", tone: "neutral" },
};

export function Brand() {
  return (
    <span className="flex items-center gap-2.5 text-[0.9375rem] font-semibold tracking-tight">
      <img src="/logo.svg" alt="" className="size-6" />
      BayesCheck
    </span>
  );
}

export function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const connection = useConnection();
  const { data: info } = useSystemInfo();
  const modules = new Map(info?.modules.map((module) => [module.id, module]));
  const available = info?.modules.filter((module) => module.available).length;

  return (
    <>
      <nav aria-label="Main" className="flex-1 p-3">
        <ul className="space-y-0.5">
          {PAGES.map(({ path, label, icon: Icon, moduleId }) => {
            const module = moduleId ? modules.get(moduleId) : undefined;
            return (
              <li key={path}>
                <NavLink
                  to={path}
                  end={path === "/"}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    cn(
                      "flex h-9 items-center gap-2.5 rounded-md px-2.5 font-medium transition-colors",
                      isActive
                        ? "bg-accent text-accent-foreground"
                        : "text-foreground/80 hover:bg-muted hover:text-foreground",
                    )
                  }
                >
                  <Icon aria-hidden className="size-4 shrink-0" />
                  <span className="flex-1 truncate">{label}</span>{" "}
                  {module && !module.available && (
                    <span className="text-xs font-normal text-foreground/70">
                      {whyUnavailable(module)}
                    </span>
                  )}
                </NavLink>
              </li>
            );
          })}
        </ul>
      </nav>

      <dl className="space-y-2 border-t px-5 py-4 text-xs [&_dt]:text-muted-foreground [&>div]:flex [&>div]:justify-between [&>div]:gap-3">
        <div>
          <dt>Modules</dt>
          <dd>{info ? `${available} of ${info.modules.length} available` : "Unknown"}</dd>
        </div>
        <div>
          <dt>API</dt>
          <dd>
            <span role="status" className="flex items-center gap-1.5">
              <StatusDot tone={connectionLabels[connection.state].tone} />
              {connectionLabels[connection.state].label}
            </span>
          </dd>
        </div>
        <div>
          <dt>Version</dt>
          <dd className="tabular-nums">{APP_VERSION}</dd>
        </div>
        <div>
          <dt>Source</dt>
          <dd>
            {REPOSITORY_URL ? (
              <a
                href={REPOSITORY_URL}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-accent-foreground hover:underline"
              >
                GitHub <ExternalLink aria-hidden className="size-3" />
              </a>
            ) : (
              "Link not configured"
            )}
          </dd>
        </div>
      </dl>
    </>
  );
}
