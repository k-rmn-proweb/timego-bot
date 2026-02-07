export interface BookingRead {
  id: number;
  master_id: number;
  client_user_id: number;
  service_id: number;
  booking_date: string;
  start_time: string;
  end_time: string;
  status: string;
  client_note: string | null;
  master_note: string | null;
  price_snapshot: number | null;
  price_formatted: string | null;
  deposit_snapshot: number | null;
  cancelled_at: string | null;
  cancellation_reason: string | null;
  created_at: string;
  master_name: string | null;
  client_name: string | null;
  service_name: string | null;
}
