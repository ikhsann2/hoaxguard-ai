export type Status = "TRUE" | "FALSE" | "MISLEADING" | "UNVERIFIED" | "MIXED";
export type ClaimStatus = "SUPPORTED" | "CONTRADICTED" | "MISLEADING" | "CONFLICTING" | "INSUFFICIENT";

export type Step = { key: string; label: string; state: "waiting" | "running" | "done" | "failed" | "skipped"; detail: string };
export type Check = { name: string; label: string; group: string; state: "ok" | "failed" | "inactive"; count: number };

export type Source = {
  id: string; title: string; publisher: string; domain: string; url: string; published_at: string | null; accessed_at: string; tier: string;
  credibility: { label?: string; author_named?: boolean; dated?: boolean; cites_primary?: string[] }; relevance: string; rating: string; cluster: number;
};
export type Evidence = { source_id: string; stance: "SUPPORT" | "CONTRADICT" | "NEUTRAL"; quote: string; explanation: string; method: string };
export type Claim = { claim: string; central: boolean; status: ClaimStatus; explanation: string; evidence: Evidence[] };

type Vote = Evidence["stance"] | null;
/** Suara tiap model untuk satu sumber. */
export type Trail = { source_id: string; final: Evidence["stance"]; llm?: Vote; nli?: Vote; factcheck?: Vote; note?: string };

export type Report = {
  id: string; kind: "text" | "image" | "url"; title: string; submitted_text: string; submitted_url: string;
  state: "queued" | "running" | "done" | "failed"; steps: Step[]; error: string; created_at: string; finished_at: string | null;
  verification_status: Status | null; confidence_level: "LOW" | "MEDIUM" | "HIGH" | null; confidence_score: number | null; confidence_calibrated: boolean;
  evidence_strength: "NONE" | "WEAK" | "MEDIUM" | "STRONG" | null; completeness: { checks?: Check[]; opened?: number; sources?: number; independent?: number };
  summary: string; reasons: string[]; claims: Claim[]; supporting_evidence: string[]; contradicting_evidence: string[]; sources: Source[];
  image: null | {
    verdict: "AUTHENTIC_CONTEXT_OK" | "AUTHENTIC_WRONG_CONTEXT" | "LIKELY_MANIPULATED" | "UNVERIFIED"; explanation: string; width: number; height: number;
    format: string; exif: Record<string, string>; ocr_text: string; description: string;
    web_matches: { title: string; url: string; domain: string; published_at: string | null }[]; indicators: { text: string }[];
  };
  context: {
    claimed_dates?: string[]; claimed_places?: string[]; oldest_source?: string | null; newest_source?: string | null; issues?: string[];
    social?: { platform: string; title: string; url: string; account: string; published_at: string | null }[];
    article?: { publisher: string; author: string; tier: string; published_at: string | null };
    methods?: { claims: string; comparison: string[]; embedding: string };
    reasoning?: Trail[][];
  };
  limitations: string[]; recommendation: string; share_token: string | null;
};

export type ListItem = { id: string; kind: Report["kind"]; title: string; state: Report["state"]; verification_status: Status | null; created_at: string; shared: boolean };
export type Paged<T> = { items: T[]; total: number; pages: number };
export type Profile = {
  id: string; email: string; full_name: string; organization: string; role: "user" | "admin"; email_verified: boolean; has_password: boolean; created_at: string;
};
export type Usage = {
  plan: string; plan_name: string; status: string; quota: number; used: number; remaining: number; ends_at: string | null; cancel_at_period_end: boolean;
  trial_available: boolean; limits: { max_image_mb: number; pdf: boolean; history: number; max_claims: number }; totals: Record<"all" | Status, number>;
};
export type Plan = {
  id: string; name: string; description: string; price_idr: number; quota: number; quota_period: string; duration_days: number | null; features: string[];
};
