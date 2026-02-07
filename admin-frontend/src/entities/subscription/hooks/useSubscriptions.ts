import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { getSubscriptions } from "../api/subscriptionApi";

export function useSubscriptions(params: Record<string, unknown>) {
  return useQuery({
    queryKey: queryKeys.subscriptions.list(params),
    queryFn: () => getSubscriptions(params),
    placeholderData: keepPreviousData,
  });
}
