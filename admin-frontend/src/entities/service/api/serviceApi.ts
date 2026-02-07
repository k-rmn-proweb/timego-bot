import apiClient from "@/shared/api/client";
import type { PaginatedResponse } from "@/shared/types/pagination";
import type { ServiceRead } from "../model/types";

export const getServices = (params: Record<string, unknown>) =>
  apiClient.get<PaginatedResponse<ServiceRead>>("/services", { params }).then((r) => r.data);
