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
