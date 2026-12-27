import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "@/services/api";

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // The API usually runs on this machine, so it works without an internet connection.
        networkMode: "always",
        staleTime: 10_000,
        retry: (failures, error) =>
          failures < 1 && !(error instanceof ApiError && error.code !== "unreachable"),
      },
    },
  });
}
