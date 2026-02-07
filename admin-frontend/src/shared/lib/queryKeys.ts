export const queryKeys = {
  dashboard: {
    all: ["dashboard"] as const,
    stats: () => [...queryKeys.dashboard.all, "stats"] as const,
  },
  users: {
    all: ["users"] as const,
    list: (params: Record<string, unknown>) => [...queryKeys.users.all, "list", params] as const,
  },
  masters: {
    all: ["masters"] as const,
    list: (params: Record<string, unknown>) =>
      [...queryKeys.masters.all, "list", params] as const,
    detail: (id: number) => [...queryKeys.masters.all, "detail", id] as const,
  },
  bookings: {
    all: ["bookings"] as const,
    list: (params: Record<string, unknown>) =>
      [...queryKeys.bookings.all, "list", params] as const,
  },
  payments: {
    all: ["payments"] as const,
    list: (params: Record<string, unknown>) =>
      [...queryKeys.payments.all, "list", params] as const,
  },
  services: {
    all: ["services"] as const,
    list: (params: Record<string, unknown>) =>
      [...queryKeys.services.all, "list", params] as const,
  },
  subscriptions: {
    all: ["subscriptions"] as const,
    list: (params: Record<string, unknown>) =>
      [...queryKeys.subscriptions.all, "list", params] as const,
  },
  plans: {
    all: ["plans"] as const,
    list: () => [...queryKeys.plans.all, "list"] as const,
  },
} as const;
