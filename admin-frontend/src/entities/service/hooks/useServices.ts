import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { getServices } from "../api/serviceApi";

export function useServices(params: Record<string, unknown>) {
  return useQuery({
    queryKey: queryKeys.services.list(params),
    queryFn: () => getServices(params),
    placeholderData: keepPreviousData,
  });
}
