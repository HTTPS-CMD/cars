export type Role = "customer" | "mechanic" | "workshop_owner" | "workshop_staff" | "supplier" | "supplier_staff" | "admin" | "support";

export interface User {
  id: number;
  phone: string;
  first_name: string;
  last_name: string;
  full_name: string;
  email: string;
  city: string;
  avatar: string | null;
  status: string;
  status_display: string;
  roles: Role[];
  referral_code: string;
  workshop: { id: number; name: string; verification_status: string; slug: string } | null;
  supplier: { id: number; name: string; verification_status: string; slug: string } | null;
  profile_completed: boolean;
  national_code_masked?: string;
  date_joined?: string;
  last_login?: string | null;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type Id = number;
export type Dict = Record<string, any>;
