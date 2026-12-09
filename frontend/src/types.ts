export type Role = "owner" | "finder" | "admin";

export interface Me {
  id: number;
  email: string;
  full_name: string;
  role: Role;
}

export interface UserProfile extends Me {
  is_active: boolean;
  created_at: string;
  report_count: number;
  claim_count: number;
  unread_notifications: number;
}

export interface MediaItem {
  id: number;
  url: string;
  content_type: string;
  size_bytes: number;
  storage_backend: string;
}

export interface ItemFeature {
  key: string;
  value: string;
}

export interface Report {
  id: number;
  report_type: "lost" | "found";
  title: string;
  description: string;
  category: string;
  color: string;
  brand: string;
  distinctive_marks: string;
  location: string;
  zone: string;
  occurred_at: string;
  status: string;
  created_at: string;
  media_urls: string[];
  media?: MediaItem[];
  features?: ItemFeature[];
  is_owner: boolean;
  review_note?: string;
  private_evidence_count?: number;
  active_claim_id?: number | null;
  active_claim_status?: string | null;
  reporter_email?: string;
  reporter_name?: string;
}

export interface Match {
  id: number;
  score: number;
  status: string;
  components: Record<string, number>;
  contradictions: string[];
  explanation: string[];
  scoring_source: string;
  visual_source: string;
  claim_id: number | null;
  claim_status: string | null;
  found_item: {
    id: number;
    title: string;
    description?: string;
    category: string;
    color: string;
    brand: string;
    distinctive_marks: string;
    location: string;
    found_at: string;
    media_urls: string[];
    status: string;
  };
  disclaimer: string;
}

export interface Question {
  check_id: number;
  question: string;
  answered: boolean;
}

export interface Claim {
  id: number;
  status: string;
  created_at: string;
  item_title: string;
  found_report_id?: number;
  match_id: number;
  recovery_code_issued: boolean;
  prompts: string[];
  questions: Question[];
  is_finder_view?: boolean;
  statement?: string;
  claimant_id?: number;
  triage_confidence?: number | null;
  matching_attributes?: string[];
  missing_evidence?: string[];
  contradictions?: string[];
  critic_flags?: string[];
  checks?: { check_id: number; result: string | null; score: number | null }[];
  match_score?: number;
  match_explanation?: string[];
  reviewer_note?: string;
  recovery_code?: string;
  pickup_guidance?: { instructions: string[] };
}

export interface TimelineEvent {
  id: number;
  agent: string;
  action: string;
  created_at: string;
  visibility: string;
  detail: Record<string, unknown>;
}

export interface AdminUser {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}
