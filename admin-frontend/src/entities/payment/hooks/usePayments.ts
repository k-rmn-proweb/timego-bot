import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { getPayments } from "../api/paymentApi";

export function usePayments(params: Record<string, unknown>) {
  return useQuery({
    queryKey: queryKeys.payments.list(params),
    queryFn: () => getPayments(params),
    placeholderData: keepPreviousData,
  });
}
