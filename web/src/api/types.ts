export interface ApiResponse<T = any> {
  code: number
  message: string
  data: T
}

export interface WebUser {
  id: number
  username: string
  nickname: string
  role: 'admin' | 'employee'
  department: string
}

export interface EmployeeItem {
  id: number
  username: string
  nickname: string
  department: string
  role: string
  status: number
  total_xp: number
  created_at: string
}

export interface BatchCreateResult {
  created_count: number
  skipped_count: number
  created: EmployeeItem[]
  skipped: { username: string; reason: string }[]
}

export interface PageData<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface DocItem {
  doc_id: string
  file_name: string
  file_type: string
  file_size: number
  status: 'processing' | 'ready' | 'failed'
  chunk_count: number
  error_message: string | null
  created_at: string
}

export interface AssessmentItem {
  assessment_id: string
  title: string
  doc_id: string
  doc_file_name: string
  question_count: number
  difficulty: string
  pass_accuracy: number
  deadline: string | null
  status: 'open' | 'closed'
  created_at: string
}

export interface MyAssessmentItem extends AssessmentItem {
  my_status: 'pending' | 'done' | 'expired'
  record_count: number
  best_accuracy: number | null
}

export interface QuestionOption {
  key: string
  text: string
}

export interface PublicQuestion {
  id: string
  type: 'single' | 'multiple' | 'judge'
  stem: string
  options: QuestionOption[]
  knowledge_point: string
  difficulty: string
  image_url?: string | null
}

export interface Question extends PublicQuestion {
  answer: string[]
  explanation: string
  source_quote?: string | null
}

export interface AssessmentStart {
  assessment_id: string
  quiz_id: string
  title: string
  summary: string
  questions: PublicQuestion[]
  pass_accuracy: number
  deadline: string | null
  started_at: string
  window_minutes: number
}

export interface AssessmentStartTask {
  task_id: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  result: AssessmentStart | null
  error_message: string | null
}

export interface AnswerCheckResult {
  question_id: string
  is_correct: boolean
  correct_answers: string[]
  explanation: string
  source_quote?: string | null
}

export interface AnswerRecordItem {
  question_id: string
  selected_answers: string[]
  is_correct: boolean
  duration_ms: number
}

export interface ReportData {
  accuracy: number
  mastered_points: string[]
  weak_points: string[]
  three_line_summary: string[]
  advice: string[]
  share_quote: string
}

export interface SubmitResult {
  accuracy: number
  passed: boolean
  report: ReportData
}

export interface RecordItem {
  record_id: number
  assessment_id: string
  assessment_title: string
  user_id: number
  username: string
  nickname: string
  department: string
  quiz_id: string
  accuracy: number
  passed: boolean
  duration_seconds: number
  created_at: string
}

export interface RecordsSummary {
  total_records: number
  unique_users: number
  passed_count: number
  pass_rate: number
  avg_accuracy: floatNumber
  avg_duration_seconds: number
}

type floatNumber = number

export interface RecordDetail {
  record: RecordItem
  questions: Question[]
  answer_records: AnswerRecordItem[]
  report: ReportData | null
}

export interface DashboardAssessmentStat {
  assessment_id: string
  title: string
  status: 'open' | 'closed'
  pass_accuracy: number
  total_records: number
  pass_rate: number
  avg_accuracy: number
}

export interface DashboardOverview {
  total_employees: number
  active_employees: number
  ready_documents: number
  total_assessments: number
  open_assessments: number
  total_records: number
  pass_rate: number
  avg_accuracy: number
  recent_assessments: DashboardAssessmentStat[]
}
