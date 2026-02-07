export interface PaymentRead {
  id: number;
  booking_id: number | null;
  subscription_id: number | null;
  payer_user_id: number;
  amount: number;
  amount_formatted: string | null;
  currency: string;
  payment_type: string;
  provider: string;
  provider_payment_id: string | null;
  status: string;
  refund_amount: number;
  refund_reason: string | null;
  refunded_at: string | null;
  created_at: string;
}
