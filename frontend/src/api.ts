import axios from 'axios'

export const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
})

export type RequestItem = {
  id: string
  title: string
  raw_text: string
  requester?: string
  department?: string
  request_type?: string
  status: string
  created_at: string
  extraction?: Record<string, unknown>
}

export type Workflow = {
  id: string
  request_id: string
  category: string
  priority: string
  status: string
  assigned_department: string
  assigned_employee: string
  approver_id: string
  sla_deadline: string
  created_at: string
  steps?: WorkflowStep[]
  approvals?: Approval[]
  execution_logs?: ExecutionLog[]
}

export type WorkflowStep = {
  id: string
  name: string
  step_type: string
  status: string
  responsible_department: string
  assigned_employee?: string
  approver_id?: string
  execution_action?: string
  expected_output?: string
  due_at?: string
}

export type Approval = {
  id: string
  workflow_id: string
  request_id: string
  approver_id: string
  required_role: string
  status: string
  comments?: string
  created_at: string
}

export type ExecutionLog = {
  id: string
  tool_name: string
  action: string
  status: string
  payload: string
  result: string
  created_at: string
}
