import apiClient from "@/shared/api/client";
import type { DashboardTrends } from "../model/types";

export const getDashboardStats = () =>
  apiClient.get<DashboardTrends>("/dashboard/stats").then((r) => r.data);
