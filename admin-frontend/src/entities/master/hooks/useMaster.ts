import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { getMaster } from "../api/masterApi";

export function useMaster(id: number | undefined) {
  return useQuery({
    queryKey: queryKeys.masters.detail(id!),
    queryFn: () => getMaster(id!),
    enabled: !!id,
  });
}
