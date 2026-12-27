export type AnswerKind = 'free_text' | 'choice' | 'multi_choice' | 'yes_no'

export interface QuestionOption {
  value: string
  label: string
}

export interface Emergency {
  message: string
  triggered_by: string[]
  advice: string
}

/** Mirrors backend app/schemas/diagnosis.py TurnOut. */
export interface Turn {
  session_id: string
  assistant_message: string
  suggestions: QuestionOption[]
  input_type: AnswerKind
  is_complete: boolean
  emergency: Emergency | null
  collected: string[]
  turn: number
  disclaimer: string
}

export interface ConditionMatch {
  condition_code: string
  condition_name: string
  score: number
  matched_evidence_labels: string[]
  rationale: string
  specialty: string | null
  urgency_level: number
}

/** Mirrors app/schemas/diagnosis.py AssessmentOut. */
export interface Assessment {
  session_id: string
  conditions: ConditionMatch[]
  collected_evidence_labels: string[]
  general_advice: string
  warning_signs: string[]
  disclaimer: string
  disclaimer_version: string
  model_version: string
  engine_type: string
  /** "demo" while the placeholder knowledge base is in use. */
  knowledge_base: string
  created_at: string
}

export interface SessionSummary {
  session_id: string
  status: 'active' | 'completed' | 'escalated' | 'abandoned'
  emergency_flagged: boolean
  started_at: string
  completed_at: string | null
  top_condition: string | null
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
}
