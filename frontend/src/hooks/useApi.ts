import { useQuery } from "@tanstack/react-query";

import { usePreferences } from "@/hooks/usePreferences";
import { api, ApiError, isNoApi } from "@/services/api";

export type ConnectionState = "checking" | "connected" | "degraded" | "offline" | "none";

export const HEALTH_KEY = "health";

export function useConnection() {
  const { preferences } = usePreferences();
  const query = useQuery({
    queryKey: [HEALTH_KEY],
    queryFn: ({ signal }) => api.health(signal),
    // Connecting an API means building the interface again, so an open page need not keep asking.
    refetchInterval: ({ state }) =>
      isNoApi(state.error) ? false : preferences.checkInterval * 1000,
    retry: false,
  });

  let state: ConnectionState = "checking";
  if (isNoApi(query.error)) {
    state = "none";
  } else if (query.isError) {
    const unreachable = query.error instanceof ApiError && query.error.code === "unreachable";
    state = unreachable ? "offline" : "degraded";
  } else if (query.isSuccess) {
    state = "connected";
  }

  return {
    state,
    version: query.data?.version,
    message: query.error?.message,
    checkedAt: Math.max(query.dataUpdatedAt, query.errorUpdatedAt) || null,
    isChecking: query.isFetching,
    check: () => void query.refetch(),
  };
}

export function useSystemInfo() {
  return useQuery({
    queryKey: ["system-info"],
    queryFn: ({ signal }) => api.systemInfo(signal),
    staleTime: 60_000,
  });
}

export function useWorkspaceSummary() {
  return useQuery({
    queryKey: ["workspace-summary"],
    queryFn: ({ signal }) => api.workspaceSummary(signal),
  });
}
