export interface UserRead {
  id: number;
  telegram_id: number;
  username: string | null;
  first_name: string;
  last_name: string | null;
  language_code: string;
  role: string;
  is_blocked: boolean;
  created_at: string;
}
