/** API service for communicating with the AEGIS Triage Agent backend */

import type { CaseInput, TriageResult, HealthResponse, ErrorResponse } from '../types/triage';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

class ApiError extends Error {
  public status: number;
  public errorResponse?: ErrorResponse;

  constructor(message: string, status: number, errorResponse?: ErrorResponse) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.errorResponse = errorResponse;
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  const contentType = response.headers.get('content-type');
  const isJson = contentType?.includes('application/json');

  if (!response.ok) {
    let errorMessage = `HTTP ${response.status}: ${response.statusText}`;
    let errorResponse: ErrorResponse | undefined;

    if (isJson) {
      try {
        const errorData = await response.json();
        errorResponse = errorData;
        errorMessage = errorData.message || errorMessage;
      } catch {
        // Ignore JSON parse errors for error responses
      }
    }
    throw new ApiError(errorMessage, response.status, errorResponse);
  }

  if (isJson) {
    return response.json();
  }
  return response.text() as unknown as T;
}

export async function checkHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/api/health`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
    },
  });
  return handleResponse<HealthResponse>(response);
}

export async function submitTriage(caseInput: CaseInput): Promise<TriageResult> {
  const response = await fetch(`${API_BASE_URL}/api/triage`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(caseInput),
  });
  return handleResponse<TriageResult>(response);
}

export function parseAvailableCaseInfo(jsonString: string): { data: Record<string, unknown> | null; error: string | null } {
  if (!jsonString.trim()) {
    return { data: {}, error: null };
  }
  try {
    const parsed = JSON.parse(jsonString);
    if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
      return { data: null, error: 'available_case_info must be a JSON object' };
    }
    return { data: parsed, error: null };
  } catch (e) {
    return { data: null, error: `Invalid JSON: ${e instanceof Error ? e.message : 'Parse error'}` };
  }
}

export function validateCaseInput(input: CaseInput): string[] {
  const errors: string[] = [];
  if (!input.case_id.trim()) {
    errors.push('Case ID is required');
  }
  if (!input.complaint_text.trim()) {
    errors.push('Complaint text is required');
  }
  return errors;
}

export { ApiError };
export type { ErrorResponse };