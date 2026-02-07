import apiClient from "@/shared/api/client";
import type { TokenResponse, AdminMe } from "@/shared/types/pagination";

export const loginTelegram = (data: Record<string, unknown>) =>
  apiClient.post<TokenResponse>("/auth/telegram", data).then((r) => r.data);

export const devLogin = (telegramId: number) =>
  apiClient
    .post<TokenResponse>("/auth/dev-login", { telegram_id: telegramId })
    .then((r) => r.data);

export const getMe = () =>
  apiClient.get<AdminMe>("/auth/me").then((r) => r.data);
