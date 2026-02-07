import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { getUsers } from "../api/userApi";

export function useUsers(params: Record<string, unknown>) {
  return useQuery({
    queryKey: queryKeys.users.list(params),
    queryFn: () => getUsers(params),
    placeholderData: keepPreviousData,
  });
}
