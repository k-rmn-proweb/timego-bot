import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { getPlans } from "../api/planApi";

export function usePlans() {
  return useQuery({
    queryKey: queryKeys.plans.list(),
    queryFn: getPlans,
  });
}
