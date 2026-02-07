import apiClient from "@/shared/api/client";
import type { PaginatedResponse } from "@/shared/types/pagination";
import type { MasterRead, MasterDetail } from "../model/types";

export const getMasters = (params: Record<string, unknown>) =>
  apiClient.get<PaginatedResponse<MasterRead>>("/masters", { params }).then((r) => r.data);

export const getMaster = (id: number) =>
  apiClient.get<MasterDetail>(`/masters/${id}`).then((r) => r.data);

export const deleteMaster = (id: number) =>
  apiClient.delete(`/masters/${id}`).then((r) => r.data);

export const approveMaster = (id: number) =>
  apiClient.patch(`/masters/${id}/approve`).then((r) => r.data);

export const rejectMaster = (id: number) =>
  apiClient.patch(`/masters/${id}/reject`).then((r) => r.data);
