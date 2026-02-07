export interface MasterRead {
  id: number;
  user_id: number;
  display_name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
  is_approved: boolean;
  is_onboarded: boolean;
  location: string | null;
  timezone: string;
  emergency_cancel_count: number;
  created_at: string;
  telegram_id: number | null;
  username: string | null;
}

export interface ScheduleTemplateRead {
  id: number;
  day_of_week: number;
  start_time: string;
  end_time: string;
  is_working: boolean;
}

export interface CancellationRuleRead {
  id: number;
  hours_before: number;
  refund_percent: number;
}

export interface ServiceRead {
  id: number;
  master_id: number;
  name: string;
  description: string | null;
  duration_minutes: number;
  price: number | null;
  price_formatted: string | null;
  deposit_amount: number | null;
  deposit_percent: number | null;
  is_active: boolean;
  sort_order: number;
  created_at: string;
  cancellation_rules: CancellationRuleRead[];
}

export interface MasterDetail extends MasterRead {
  services: ServiceRead[];
  schedule: ScheduleTemplateRead[];
}
