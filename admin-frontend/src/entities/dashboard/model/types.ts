export interface DashboardStats {
  total_users: number;
  total_masters: number;
  active_masters: number;
  total_bookings: number;
  total_revenue_tiyin: number;
  total_revenue_formatted: string;
  bookings_today: number;
  bookings_this_month: number;
}

export interface TrendPoint {
  date: string;
  count: number;
}

export interface DashboardTrends {
  stats: DashboardStats;
  bookings_trend: TrendPoint[];
}
