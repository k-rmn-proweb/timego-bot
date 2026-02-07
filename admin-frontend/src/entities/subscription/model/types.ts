export interface SubscriptionRead {
  id: number;
  master_id: number;
  plan_id: number;
  status: string;
  billing_period: string;
  current_period_start: string;
  current_period_end: string;
  auto_renew: boolean;
  created_at: string;
  master_name: string | null;
  plan_name: string | null;
}
