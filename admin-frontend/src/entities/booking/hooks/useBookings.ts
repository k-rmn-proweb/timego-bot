import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { getBookings } from "../api/bookingApi";

export function useBookings(params: Record<string, unknown>) {
  return useQuery({
    queryKey: queryKeys.bookings.list(params),
    queryFn: () => getBookings(params),
    placeholderData: keepPreviousData,
  });
}
