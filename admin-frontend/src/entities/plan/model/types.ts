export interface PlanRead {
  id: number;
  name: string;
  display_name: string;
  price_monthly: number;
  price_monthly_formatted: string | null;
  price_yearly: number | null;
  max_services: number;
  max_bookings_per_month: number;
  features: Record<string, unknown> | null;
  is_active: boolean;
}
