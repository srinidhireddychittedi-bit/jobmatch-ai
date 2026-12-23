// The shapes the backend returns. Each mirrors a Pydantic model; the file next to each type
// names it, so a change on one side is easy to follow to the other.

// api/auth.py: UserOut. is_admin only decides what the page offers; the API checks it again.
export type User = {
  id: number;
  email: string;
  is_admin: boolean;
  session_expires_at?: string | null;
};

// recommendations/service.py: JobCard
export type JobCard = {
  id: number;
  title: string;
  company: string | null;
  location: string | null;
  remote_type: string | null;
  seniority: string | null;
  employment_type: string | null;
  salary_min: number | null;
  salary_max: number | null;
  currency: string | null;
  posted_at: string | null;
  url: string;
  source: string;
  attribution: string | null;
  status: string;
};

// api/jobs.py: JobDetails. null skills = the posting hasn't been read yet (unknown).
export type JobDetails = JobCard & {
  salary_text: string | null;
  description: string;
  required_skills: string[] | null;
  preferred_skills: string[] | null;
};

// search/filters.py: SearchFilters
export type SearchFilters = {
  locations: string[];
  remote_types: string[];
  seniorities: string[];
  employment_types: string[];
  salary_floor: number | null;
  include_unknown_salary: boolean;
  posted_within_days: number | null;
  exclude_keywords: string[];
};

// search/service.py: JobResult, SearchResponse
export type JobResult = JobCard & { snippet: string };
export type SearchResponse = {
  query: string;
  search_text: string;
  parsed_by: "llm" | "rules" | "none";
  filters: SearchFilters;
  mode: string;
  results: JobResult[];
  latency_ms: number;
};

// recommendations/explain.py: Explanation
export type Explanation = {
  matched_skills: string[];
  missing_required_skills: string[];
  missing_preferred_skills: string[];
  reasons: string[];
  concerns: string[];
  unknown: string[];
};

// recommendations/service.py: RecommendedJob, Recommendations
export type RecommendedJob = JobCard & {
  score: number;
  contributions: Record<string, number>;
  features: Record<string, number | null>;
  explanation: Explanation;
};
export type Recommendations = {
  ranking: "weighted" | "vector";
  personalised: boolean;
  liked: number;
  dismissed: number;
  notes: string[];
  results: RecommendedJob[];
};

// api/recommendations.py: HistoryEntry, PreferencesResponse
export type HistoryEntry = { type: string; at: string; job: JobCard };
export type Preferences = {
  remote_preference: "onsite" | "hybrid" | "remote" | null;
  locations: string[];
  salary_floor: number | null;
  salary_currency: string | null;
  excluded_keywords: string[];
};
export type PreferencesResponse = {
  stated: Preferences;
  inferred: { saved: number; dismissed: number; active: boolean; note: string };
};

// profile/models.py: CandidateProfile
export type SkillEntry = { name: string; level?: string | null; years?: number | null };
export type Experience = {
  title: string;
  company?: string | null;
  start?: string | null;
  end?: string | null;
  current?: boolean;
};
export type Education = { degree?: string | null; field?: string | null; institution?: string | null };
export type CandidateProfile = Preferences & {
  target_titles: string[];
  seniority: string | null;
  years_experience: number | null;
  skills: SkillEntry[];
  experience: Experience[];
  education: Education[];
  certifications: string[];
};

// api/profile.py: DraftResponse, ProfileResponse
export type Draft = {
  profile: CandidateProfile;
  method: string;
  unmatched_skills: string[];
  removed: string[];
  redacted: string[];
  notes: string[];
};
export type StoredProfile = {
  profile: CandidateProfile;
  matched_skills: string[];
  embedded: boolean;
  updated_at: string;
};

// api/agent.py and agent/loop.py
export type Conversation = { id: number; title: string | null; created_at: string };
export type TraceStep = {
  tool: string;
  arguments?: unknown;
  status: string;
  result?: unknown;
  latency_ms: number;
};
export type Action = { tool: string; text: string; job_id: number | null };
export type CoverLetter = { job_id: number; text: string; method: string; placeholders: string[]; notes: string[] };
export type AgentReply = {
  session_id: number;
  message: string;
  method: "llm" | "fallback";
  stopped: string;
  jobs: JobCard[];
  actions: Action[];
  cover_letter: CoverLetter | null;
  trace: TraceStep[];
  notes: string[];
  replayed: boolean;
  message_id?: number | null;
};
export type StoredMessage = {
  id: number;
  role: string;
  content: string | null;
  tool_calls: unknown;
  created_at: string;
};
export type Memory = { id: number; kind: "preference" | "fact"; content: string; created_at: string };

// api/feedback.py: FeedbackOut
export type Feedback = {
  id: number;
  job_id: number | null;
  message_id: number | null;
  rating: 1 | -1;
  reason: string | null;
  comment: string | null;
  impression_id: number | null;
  created_at: string;
  updated_at: string | null;
};

// api/admin.py: Stats
export type Metric = {
  key: string;
  group: string;
  label: string;
  value: number | null;
  denominator: number | null;
  definition: string;
};
export type AdminStats = {
  generated_at: string;
  metrics: Metric[];
  jobs_by_source: {
    name: string;
    active: number;
    expired: number;
    last_success_at: string | null;
    last_status: string | null;
    dead_letters: number;
  }[];
  llm_by_purpose: {
    purpose: string;
    calls: number;
    errors: number;
    tokens: number;
    mean_latency_ms: number | null;
    estimated_cost_usd: number;
  }[];
};

export type WalkthroughStep = {
  id: string;
  title: string;
  method: "real" | "scripted" | "simulated_failure";
  method_note: string;
  summary: string;
  highlights: string[];
  details: Record<string, unknown>;
};
export type Walkthrough = {
  meta: Record<string, string | number | null> & { title: string; note: string };
  methods: Record<string, string>;
  steps: WalkthroughStep[];
};
