export type Profile = {
  business: {
    store_id: string;
    business_name: string;
    brand_name: string;
    config_version: string;
    business_category: string;
    gbp_location_id: string;
  };
  taxonomy_version: string;
  policy_version: string;
};
export type Session = { actor: string; csrf_token: string; stores: string[] };
type Evidence = { start: number; end: number; quote: string };
type Provenance = {
  model_id: string;
  prompt_version: string;
  trace_id: string;
};
type Analysis = {
  analysis_id: string;
  revision: number;
  overall_sentiment: string;
  overall_confidence: number | null;
  ai_analysis: string;
  language: string;
  uncertainty_reasons: string[];
  attributes: {
    attribute: string;
    mention: string;
    sentiment: string;
    customer_feedback: string;
    recommended_improvement_area: string;
    evidence: Evidence[];
  }[];
  provenance: Provenance;
};
type Reply = {
  timeline?: {
    attempts: number;
    issues: string[];
    decision: string;
    store_max: number | null;
    other_store_max: number | null;
  }[];
  revision: number;
  generated_response: string | null;
  response_language: string;
  guardrail_status: string;
  approval_status: string;
  generation_status: string;
  reason_codes: string[];
  manual_review_reason: string;
  contextual_relevance: string;
  provenance: Provenance;
  uniqueness: {
    store_max: number | null;
    other_store_max: number | null;
    lexical: boolean;
    compared_count: number;
    attempts: number;
    threshold: number;
    decision: string;
    embedding_model: string;
  };
};
export type Flow = {
  workflow_id: string;
  status: string;
  version: number;
  trace_id: string;
  profile: Profile;
  created: string;
  review: {
    review_text: string;
    review_id: string;
    source: string;
    review_date: string;
    star_rating: number | null;
  };
  analysis?: Analysis;
  reply?: Reply;
  history: Reply[];
  steps: {
    name: string;
    status: string;
    updated_at: string;
    job_id?: string;
    attempt: number;
    error?: string;
    retryable?: boolean;
    next_attempt?: string;
  }[];
};
