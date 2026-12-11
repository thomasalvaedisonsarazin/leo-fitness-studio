export type Role = 'admin' | 'staff';
export type MemberState = 'active' | 'frozen' | 'inactive';
export type StatusCode =
  | 'ACTIVE'
  | 'DUE_SOON'
  | 'DUE_URGENT'
  | 'EXPIRED'
  | 'FROZEN'
  | 'INACTIVE'
  | 'NO_PLAN';
export type Colour = 'active' | 'soon' | 'urgent' | 'denied' | 'checkout';

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  has_pin: boolean;
  last_login_at: string | null;
}

export interface Tokens {
  access_token: string;
  refresh_token: string;
}

export interface Plan {
  id: number;
  name: string;
  duration_days: number;
  price_inr: number | null;
  is_active: boolean;
}

export interface MembershipStatus {
  status: StatusCode;
  allowed: boolean;
  days_left: number | null;
  end_date: string | null;
  colour: Colour;
}

export interface Member {
  id: number;
  member_code: string;
  full_name: string;
  phone: string;
  email: string | null;
  gender: 'male' | 'female' | 'other' | null;
  date_of_birth: string | null;
  status: MemberState;
  biometric_user_id: string | null;
  notes: string | null;
  current_end_date: string | null;
  has_photo: boolean;
  membership: MembershipStatus | null;
  created_at: string;
}

export interface MembershipRow {
  id: number;
  plan_id: number;
  plan_name: string;
  start_date: string;
  end_date: string;
  amount_paid_inr: number | null;
  payment_note: string | null;
  created_at: string;
}

export interface Visit {
  id: number;
  member_id: number;
  member_name: string;
  member_code: string;
  check_in_at: string;
  check_out_at: string | null;
  check_in_source: string;
  check_out_source: string | null;
  status_at_entry: StatusCode;
  days_left_at_entry: number | null;
}

export interface MemberDetail extends Member {
  memberships: MembershipRow[];
  visits: Visit[];
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ScanResult {
  result: 'check_in' | 'check_out' | 'denied' | 'duplicate';
  reason: string;
  title: string;
  message: string;
  colour: Colour;
  time: string;
  member: { name: string; code: string; photo: string | null } | null;
  status: StatusCode | null;
  days_left: number | null;
  end_date: string | null;
}

export interface KioskConfig {
  gym_name: string;
  popup_seconds: number;
  device_name: string;
  demo_mode: boolean;
}

export interface DueItem {
  member_id: number;
  member_code: string;
  full_name: string;
  phone: string;
  end_date: string;
  days_left: number;
}

export interface Attempt {
  id: number;
  member_code_entered: string;
  member_name: string | null;
  result: string;
  reason: string;
  source: string;
  created_at: string;
}

export interface Dashboard {
  now: string;
  timezone: string;
  inside_now: Visit[];
  today_checkins: number;
  due_urgent: DueItem[];
  due_soon: DueItem[];
  expired_recent: DueItem[];
  denied_today: Attempt[];
  total_members: number;
  live_members: number;
  clock_confirmed_at: string | null;
  clock_warning: string | null;
  last_usb_backup_at: string | null;
  usb_backup_overdue: boolean;
  demo_mode: boolean;
}

export interface GymSettings {
  gym_name: string;
  soon_days: number;
  urgent_days: number;
  auto_checkout_time: string;
  duplicate_window_seconds: number;
  popup_seconds: number;
  member_code_prefix: string;
  staff_idle_lock_minutes: number;
  clock_confirmed_at: string | null;
  last_backup_at: string | null;
  last_usb_backup_at: string | null;
}

export interface KioskDevice {
  id: number;
  name: string;
  is_active: boolean;
  last_seen_at: string | null;
  created_at: string;
}

export interface AccessDevice {
  id: number;
  name: string;
  vendor: string;
  model: string | null;
  address: string | null;
  direction: 'in' | 'out' | 'both';
  is_active: boolean;
  last_seen_at: string | null;
}

export interface DemoInfo {
  kiosk_token: string;
  logins: { role: string; email: string; password: string; pin: string }[];
  try_ids: { code: string; label: string }[];
  resets: string;
}
