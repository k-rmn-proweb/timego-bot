import { useMutation, useQueryClient } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { approveMaster, rejectMaster } from "../api/masterApi";

export function useApproveMaster() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: number) => approveMaster(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.masters.all });
    },
  });
}

export function useRejectMaster() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: number) => rejectMaster(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.masters.all });
    },
  });
}
