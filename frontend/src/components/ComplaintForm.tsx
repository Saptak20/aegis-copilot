/** Complaint form component with validation and JSON editor for available_case_info */

import { useState, useCallback, useRef, useEffect } from 'react';
import type { CaseInput, FormState } from '../types/triage';
import { ErrorMessage } from './ErrorMessage';
import { LoadingState } from './LoadingState';
import { validateCaseInput, parseAvailableCaseInfo } from '../services/triageApi';

interface ComplaintFormProps {
  onSubmit: (input: CaseInput) => void;
  isLoading: boolean;
  initialData?: Partial<FormState>;
  onReset?: () => void;
}

export function ComplaintForm({ onSubmit, isLoading, initialData, onReset }: ComplaintFormProps) {
  const [formState, setFormState] = useState<FormState>({
    case_id: initialData?.case_id || '',
    complaint_text: initialData?.complaint_text || '',
    available_case_info: initialData?.available_case_info || '{}',
    available_case_info_parsed: initialData?.available_case_info_parsed || {},
    available_case_info_error: initialData?.available_case_info_error || null,
  });
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Sync form state with initialData changes (e.g., when demo case is selected)
  useEffect(() => {
    if (initialData) {
      setFormState({
        case_id: initialData.case_id || '',
        complaint_text: initialData.complaint_text || '',
        available_case_info: initialData.available_case_info || '{}',
        available_case_info_parsed: initialData.available_case_info_parsed || {},
        available_case_info_error: initialData.available_case_info_error || null,
      });
      setTouched({});
      setSubmitError(null);
    }
  }, [initialData]);

  // Auto-resize textareas
  const autoResize = useCallback((e: React.ChangeEvent<HTMLTextAreaElement>) => {
    e.target.style.height = 'auto';
    e.target.style.height = `${e.target.scrollHeight}px`;
  }, []);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${textareaRef.current.scrollHeight}px`;
    }
  }, []);

  const handleComplaintChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setFormState(prev => ({ ...prev, complaint_text: e.target.value }));
    setTouched(prev => ({ ...prev, complaint_text: true }));
    if (submitError) setSubmitError(null);
  };

  const handleAvailableCaseInfoChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const value = e.target.value;
    setFormState(prev => ({ ...prev, available_case_info: value }));
    setTouched(prev => ({ ...prev, available_case_info: true }));

    const { data, error } = parseAvailableCaseInfo(value);
    setFormState(prev => ({
      ...prev,
      available_case_info_parsed: data,
      available_case_info_error: error,
    }));
  };

  const handleBlur = (field: keyof FormState) => {
    setTouched(prev => ({ ...prev, [field]: true }));
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    // Validate required fields
    const validationErrors = validateCaseInput({
      case_id: formState.case_id,
      complaint_text: formState.complaint_text,
      available_case_info: formState.available_case_info_parsed || {},
    });

    if (formState.available_case_info_error) {
      validationErrors.push(formState.available_case_info_error);
    }

    if (validationErrors.length > 0) {
      setSubmitError(validationErrors.join('. '));
      // Mark all fields as touched to show validation
      setTouched({ case_id: true, complaint_text: true, available_case_info: true });
      return;
    }

    setSubmitError(null);
    onSubmit({
      case_id: formState.case_id.trim(),
      complaint_text: formState.complaint_text.trim(),
      available_case_info: formState.available_case_info_parsed || {},
    });
  };

  const handleReset = () => {
    // Generate a new UUID for a new complaint
    const newCaseId = typeof crypto !== 'undefined' && crypto.randomUUID
      ? crypto.randomUUID()
      : `MANUAL-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
    
    setFormState({
      case_id: newCaseId,
      complaint_text: '',
      available_case_info: '{}',
      available_case_info_parsed: {},
      available_case_info_error: null,
    });
    setSubmitError(null);
    setTouched({});
    onReset?.();
  };

  const getFieldError = (field: keyof FormState): string | undefined => {
    if (!touched[field]) return undefined;

    switch (field) {
      case 'case_id':
        return !formState.case_id.trim() ? 'Case ID is required' : undefined;
      case 'complaint_text':
        return !formState.complaint_text.trim() ? 'Complaint text is required' : undefined;
      case 'available_case_info':
        return formState.available_case_info_error || undefined;
      default:
        return undefined;
    }
  };

  return (
    <form onSubmit={handleSubmit} style={styles.form} noValidate>
      <div style={styles.section}>
        <div style={styles.fieldGroup}>
          <label htmlFor="case_id" style={styles.label}>
            Case ID <span style={styles.required}>*</span>
          </label>
          <input
            id="case_id"
            type="text"
            value={formState.case_id}
            onBlur={() => handleBlur('case_id')}
            disabled={isLoading}
            readOnly
            style={{
              ...styles.input,
              borderColor: getFieldError('case_id') ? '#ef4444' : undefined,
              backgroundColor: '#f9fafb',
              color: '#6b7280',
            }}
            aria-invalid={getFieldError('case_id') ? 'true' : 'false'}
            aria-describedby={getFieldError('case_id') ? 'case_id-error' : undefined}
          />
          {getFieldError('case_id') && (
            <p id="case_id-error" style={styles.fieldError}>{getFieldError('case_id')}</p>
          )}
        </div>

        <div style={styles.fieldGroup}>
          <label htmlFor="complaint_text" style={styles.label}>
            Complaint Text <span style={styles.required}>*</span>
          </label>
          <textarea
            id="complaint_text"
            ref={textareaRef}
            value={formState.complaint_text}
            onChange={handleComplaintChange}
            onBlur={() => handleBlur('complaint_text')}
            disabled={isLoading}
            onInput={autoResize}
            style={{
              ...styles.textarea,
              borderColor: getFieldError('complaint_text') ? '#ef4444' : undefined,
            }}
            aria-invalid={getFieldError('complaint_text') ? 'true' : 'false'}
            aria-describedby={getFieldError('complaint_text') ? 'complaint_text-error' : undefined}
            placeholder="Describe the customer's complaint..."
            rows={4}
          />
          {getFieldError('complaint_text') && (
            <p id="complaint_text-error" style={styles.fieldError}>{getFieldError('complaint_text')}</p>
          )}
          <p style={styles.hint}>
            Enter the raw customer complaint text. Be as specific as possible.
          </p>
        </div>
      </div>

      <div style={styles.section}>
        <label htmlFor="available_case_info" style={styles.label}>
          Available Case Information (JSON)
        </label>
        <div style={styles.jsonEditorWrapper}>
          <textarea
            id="available_case_info"
            value={formState.available_case_info}
            onChange={handleAvailableCaseInfoChange}
            onBlur={() => handleBlur('available_case_info')}
            disabled={isLoading}
            onInput={autoResize}
            style={{
              ...styles.jsonTextarea,
              borderColor:
                getFieldError('available_case_info') ? '#ef4444' :
                formState.available_case_info_parsed !== null ? '#22c55e' : undefined,
            }}
            aria-invalid={getFieldError('available_case_info') ? 'true' : 'false'}
            aria-describedby={getFieldError('available_case_info') ? 'available_case_info-error' : 'available_case_info-hint'}
            placeholder='{"payments": [...], "orders": [...], "customer": {...}, "security_assessment": {...}}'
            rows={8}
            spellCheck={false}
          />
          {getFieldError('available_case_info') && (
            <p id="available_case_info-error" style={styles.fieldError}>{getFieldError('available_case_info')}</p>
          )}
          <p id="available_case_info-hint" style={styles.hint}>
            Optional. Provide system context as valid JSON. Leave as <code>{'{}'}</code> if none.
            <br />
            <strong>Do not fabricate security_assessment data.</strong> Only include if genuinely available from your systems.
          </p>
        </div>
      </div>

      {submitError && (
        <ErrorMessage error={submitError} onDismiss={() => setSubmitError(null)} />
      )}

      <div style={styles.actions}>
        <button
          type="button"
          onClick={handleReset}
          disabled={isLoading}
          style={styles.resetButton}
          aria-label="Start new complaint"
        >
          New Complaint
        </button>
        <button
          type="submit"
          disabled={isLoading}
          style={styles.submitButton}
        >
          {isLoading ? <LoadingState size="sm" message="" /> : 'Analyze Complaint'}
        </button>
      </div>
    </form>
  );
}

const styles: Record<string, React.CSSProperties> = {
  form: {
    display: 'flex',
    flexDirection: 'column',
    gap: '24px',
  },
  section: {
    display: 'flex',
    flexDirection: 'column',
    gap: '16px',
  },
  fieldGroup: {
    display: 'flex',
    flexDirection: 'column',
    gap: '6px',
  },
  label: {
    fontSize: '0.875rem',
    fontWeight: 500,
    color: '#374151',
  },
  required: {
    color: '#ef4444',
    marginLeft: '2px',
  },
  input: {
    padding: '10px 12px',
    fontSize: '0.875rem',
    border: '1px solid #d1d5db',
    borderRadius: '6px',
    backgroundColor: '#fff',
    color: '#1f2937',
    transition: 'border-color 0.15s, box-shadow 0.15s',
    outline: 'none',
  },
  textarea: {
    ...({
      padding: '10px 12px',
      fontSize: '0.875rem',
      fontFamily: 'inherit',
      border: '1px solid #d1d5db',
      borderRadius: '6px',
      backgroundColor: '#fff',
      color: '#1f2937',
      transition: 'border-color 0.15s, box-shadow 0.15s',
      outline: 'none',
      resize: 'vertical',
      minHeight: '100px',
      lineHeight: 1.5,
    } as React.CSSProperties),
  },
  jsonTextarea: {
    ...({
      padding: '10px 12px',
      fontSize: '0.8125rem',
      fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
      border: '1px solid #d1d5db',
      borderRadius: '6px',
      backgroundColor: '#fafafa',
      color: '#1f2937',
      transition: 'border-color 0.15s, box-shadow 0.15s',
      outline: 'none',
      resize: 'vertical',
      minHeight: '150px',
      lineHeight: 1.6,
    } as React.CSSProperties),
  },
  jsonEditorWrapper: {
    position: 'relative',
  },
  fieldError: {
    margin: '4px 0 0',
    fontSize: '0.8125rem',
    color: '#ef4444',
  },
  hint: {
    margin: '6px 0 0',
    fontSize: '0.75rem',
    color: '#6b7280',
    lineHeight: 1.5,
  },
  actions: {
    display: 'flex',
    justifyContent: 'flex-end',
    gap: '12px',
    paddingTop: '8px',
    borderTop: '1px solid #e5e7eb',
    marginTop: '8px',
  },
  resetButton: {
    padding: '10px 20px',
    fontSize: '0.875rem',
    fontWeight: 500,
    color: '#374151',
    backgroundColor: '#fff',
    border: '1px solid #d1d5db',
    borderRadius: '6px',
    cursor: 'pointer',
    transition: 'background-color 0.15s, border-color 0.15s',
  },
  submitButton: {
    padding: '10px 24px',
    fontSize: '0.875rem',
    fontWeight: 600,
    color: '#fff',
    backgroundColor: '#2563eb',
    border: 'none',
    borderRadius: '6px',
    cursor: 'pointer',
    transition: 'background-color 0.15s',
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
  },
};