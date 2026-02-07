export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  offset: number;
  limit: number;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface AdminMe {
  telegram_id: number;
  first_name?: string;
  username?: string;
}
