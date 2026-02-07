import apiClient from "@/shared/api/client";
import type { PaginatedResponse } from "@/shared/types/pagination";
import type { SubscriptionRead } from "../model/types";

export const getSubscriptions = (params: Record<string, unknown>) =>
  apiClient
    .get<PaginatedResponse<SubscriptionRead>>("/subscriptions", { params })
    .then((r) => r.data);
