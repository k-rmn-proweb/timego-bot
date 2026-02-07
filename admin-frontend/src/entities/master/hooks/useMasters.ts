import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { getMasters } from "../api/masterApi";

export function useMasters(params: Record<string, unknown>) {
  return useQuery({
    queryKey: queryKeys.masters.list(params),
    queryFn: () => getMasters(params),
    placeholderData: keepPreviousData,
  });
}
