import apiClient from "@/shared/api/client";
import type { PaginatedResponse } from "@/shared/types/pagination";
import type { UserRead } from "../model/types";

export const getUsers = (params: Record<string, unknown>) =>
  apiClient.get<PaginatedResponse<UserRead>>("/users", { params }).then((r) => r.data);
