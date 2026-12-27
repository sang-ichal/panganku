export type UserRole = "FARMER" | "BUYER" | "ADMIN";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  phone?: string | null;
  is_demo: boolean;
  profile: Record<string, any>;
  created_at: string;
}

export interface AgentExecutionLog {
  id: string;
  step_order: number;
  step_name: string;
  tool_name?: string | null;
  tool_input?: Record<string, any> | null;
  tool_output?: Record<string, any> | null;
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED" | "AWAITING_APPROVAL";
  duration_ms: number;
  error_message?: string | null;
}

export interface ApprovalRequest {
  id: string;
  conversation_id?: string | null;
  action_type: string;
  target_entity_type: string;
  target_entity_id: string;
  proposed_payload: Record<string, any>;
  reasoning_summary: string;
  supporting_data?: Record<string, any>;
  financial_impact?: Record<string, any>;
  potential_risks?: string[];
  status: "PENDING" | "APPROVED" | "REJECTED" | "EXECUTED" | "FAILED";
  decision_note?: string | null;
  decided_at?: string | null;
  executed_at?: string | null;
  verification_result?: Record<string, any> | null;
  created_at?: string;
}

export interface AgentMessage {
  id: string;
  role: "USER" | "ASSISTANT" | "SYSTEM";
  content: string;
  structured_data?: {
    type?: string;
    title?: string;
    engine_mode?: string;
    metrics?: { label: string; value: string }[];
    recommendation?: string;
    risks?: string[];
    assumptions?: string[];
    external_news?: {
      title: string;
      link: string;
      published?: string;
      source?: string;
    }[];
  } | null;
  created_at: string;
}
