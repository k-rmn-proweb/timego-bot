import { useMutation, useQueryClient } from "@tanstack/react-query";
import { queryKeys } from "@/shared/lib/queryKeys";
import { deleteMaster } from "../api/masterApi";

export function useDeleteMaster() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: number) => deleteMaster(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.masters.all });
    },
  });
}
