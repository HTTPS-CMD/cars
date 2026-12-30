"use client";

import { useMutation, useQuery, useQueryClient, type UseQueryOptions } from "@tanstack/react-query";
import { toast } from "sonner";

import { api, ApiError } from "@/lib/api";

export function useApi<T = any>(path: string | null, params?: Record<string, any>, options?: Partial<UseQueryOptions<T>>) {
  return useQuery<T>({
    queryKey: [path, params ?? {}],
    queryFn: () => api<T>(path as string, { params }),
    enabled: !!path && (options?.enabled ?? true),
    ...options,
  });
}

type MutateArgs = { path: string; method?: string; body?: any };

export function useAction<T = any>(opts: { success?: string; invalidate?: (string | null)[]; onSuccess?: (data: T) => void; silentError?: boolean } = {}) {
  const qc = useQueryClient();
  return useMutation<T, ApiError, MutateArgs>({
    mutationFn: ({ path, method = "POST", body }) => api<T>(path, { method, body }),
    onSuccess: (data) => {
      if (opts.success) toast.success(opts.success);
      (opts.invalidate ?? []).forEach((key) =>
        qc.invalidateQueries({ predicate: (q) => !key || String(q.queryKey[0] ?? "").startsWith(key) }),
      );
      opts.onSuccess?.(data);
    },
    onError: (e) => {
      if (!opts.silentError) toast.error(e.message);
    },
  });
}
