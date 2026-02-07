import apiClient from "@/shared/api/client";
import type { PaginatedResponse } from "@/shared/types/pagination";
import type { BookingRead } from "../model/types";

export const getBookings = (params: Record<string, unknown>) =>
  apiClient.get<PaginatedResponse<BookingRead>>("/bookings", { params }).then((r) => r.data);
