import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/services/api";

const LISTS = ["datasets", "list"];
const SUMMARY = ["workspace-summary"];
const one = (id: string) => ["datasets", "one", id];

export function useDatasets(offset: number, limit: number) {
  return useQuery({
    queryKey: [...LISTS, offset, limit],
    queryFn: ({ signal }) => api.datasets(offset, limit, signal),
    placeholderData: keepPreviousData,
  });
}

// A stored dataset never changes, so it does not have to be fetched again.

export function useDataset(id: string) {
  return useQuery({
    queryKey: [...one(id), "detail"],
    queryFn: ({ signal }) => api.dataset(id, signal),
    staleTime: Infinity,
  });
}

export function usePreview(id: string, offset: number, limit: number) {
  return useQuery({
    queryKey: [...one(id), "preview", offset, limit],
    queryFn: ({ signal }) => api.preview(id, offset, limit, signal),
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  });
}

export function useProfile(id: string) {
  return useQuery({
    queryKey: [...one(id), "profile"],
    queryFn: ({ signal }) => api.profile(id, signal),
    staleTime: Infinity,
  });
}

export function useUploadDataset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.uploadDataset,
    onSuccess: (detail) => {
      queryClient.setQueryData([...one(detail.id), "detail"], detail);
      void queryClient.invalidateQueries({ queryKey: LISTS });
      void queryClient.invalidateQueries({ queryKey: SUMMARY });
    },
  });
}

export function useDeleteDataset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.deleteDataset,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: LISTS });
      void queryClient.invalidateQueries({ queryKey: SUMMARY });
    },
  });
}

/** Call after leaving the page of a deleted dataset, so that nothing asks for it again. */
export function useForgetDataset() {
  const queryClient = useQueryClient();
  return (id: string) => queryClient.removeQueries({ queryKey: one(id) });
}
