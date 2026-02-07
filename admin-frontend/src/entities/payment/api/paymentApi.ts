import apiClient from "@/shared/api/client";
import type { PaginatedResponse } from "@/shared/types/pagination";
import type { PaymentRead } from "../model/types";

export const getPayments = (params: Record<string, unknown>) =>
  apiClient.get<PaginatedResponse<PaymentRead>>("/payments", { params }).then((r) => r.data);
