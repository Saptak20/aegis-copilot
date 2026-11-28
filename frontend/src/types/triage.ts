/** Type definitions matching the backend Pydantic contracts */

export type IssueCategory =
  | 'PAYMENT_ISSUE'
  | 'DUPLICATE_PAYMENT'
  | 'REFUND_DELAY'
  | 'ORDER_STATUS_OR_DELIVERY'
  | 'WRONG_OR_DAMAGED_ITEM'
  | 'ACCOUNT_OR_SECURITY'
  | 'TECHNICAL_ISSUE'
  | 'INVOICE_OR_BILLING'
  | 'GENERAL_QUERY'
  | 'UNCLEAR';

export type Priority = 'P0' | 'P1' | 'P2' | 'P3';

export type EntityType =
  | 'ORDER_ID'
  | 'PAYMENT_ID'
  | 'CUSTOMER_ID'
  | 'TRANSACTION_ID'
  | 'INVOICE_ID'
  | 'PRODUCT_ID'
  | 'AMOUNT'
  | 'CURRENCY'
  | 'PAYMENT_STATUS'
  | 'ORDER_STATUS'
  | 'DATE'
  | 'TIME'
  | 'QUANTITY';

export type EntitySource = 'complaint_text' | 'available_case_info';

export interface Entity {
  type: EntityType;
  value: string;
  source: EntitySource;
}

export interface TriageResult {
  issue_category: IssueCategory;
  summary: string;
  entities: Entity[];
  priority: Priority;
  missing_information: string[];
}

export interface CaseInput {
  case_id: string;
  complaint_text: string;
  available_case_info: Record<string, unknown>;
}

export interface HealthResponse {
  status: string;
  service: string;
}

export interface ErrorDetail {
  message: string;
  code: string;
  field?: string;
}

export interface ErrorResponse {
  error: string;
  message: string;
  details: ErrorDetail[];
}

export interface DemoCase {
  case_id: string;
  complaint_text: string;
  available_case_info: Record<string, unknown>;
}

export interface FormState {
  case_id: string;
  complaint_text: string;
  available_case_info: string; // JSON string for the textarea
  available_case_info_parsed: Record<string, unknown> | null;
  available_case_info_error: string | null;
}

export interface ApiState<T> {
  data: T | null;
  error: ErrorResponse | string | null;
  loading: boolean;
}