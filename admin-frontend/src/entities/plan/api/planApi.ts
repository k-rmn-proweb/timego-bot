import apiClient from "@/shared/api/client";
import type { PlanRead } from "../model/types";

export const getPlans = () =>
  apiClient.get<PlanRead[]>("/subscriptions/plans").then((r) => r.data);
