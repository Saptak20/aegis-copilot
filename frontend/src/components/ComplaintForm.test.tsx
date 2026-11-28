import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ComplaintForm } from '../components/ComplaintForm';
import { PriorityBadge } from '../components/PriorityBadge';
import { EntityList } from '../components/EntityList';
import { MissingInformation } from '../components/MissingInformation';
import { ErrorMessage } from '../components/ErrorMessage';
import { parseAvailableCaseInfo, validateCaseInput } from '../services/triageApi';
import type { CaseInput, Entity } from '../types/triage';

describe('ComplaintForm', () => {
  const mockOnSubmit = vi.fn();
  const mockOnReset = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders all required fields', () => {
    render(<ComplaintForm onSubmit={mockOnSubmit} isLoading={false} onReset={mockOnReset} />);

    expect(screen.getByLabelText(/case id/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/complaint text/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/available case information/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /analyze complaint/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /start new complaint/i })).toBeInTheDocument();
  });

  it('shows validation errors for empty required fields on submit', async () => {
    render(<ComplaintForm onSubmit={mockOnSubmit} isLoading={false} onReset={mockOnReset} />);

    fireEvent.click(screen.getByRole('button', { name: /analyze complaint/i }));

    // Check field-specific error messages (not the combined error message)
    await waitFor(() => {
      expect(screen.getByText(/^Case ID is required$/)).toBeInTheDocument();
    });
    await waitFor(() => {
      expect(screen.getByText(/^Complaint text is required$/)).toBeInTheDocument();
    });
    expect(mockOnSubmit).not.toHaveBeenCalled();
  });

  it('shows validation error for invalid JSON', () => {
    render(<ComplaintForm onSubmit={mockOnSubmit} isLoading={false} onReset={mockOnReset} />);

    const jsonTextarea = screen.getByLabelText(/available case information/i);
    fireEvent.change(jsonTextarea, { target: { value: 'invalid json' } });
    fireEvent.blur(jsonTextarea);

    // The error message appears in the error paragraph with specific text
    expect(screen.getByText(/Invalid JSON:/)).toBeInTheDocument();
  });

  it('calls onSubmit with valid data', () => {
    render(<ComplaintForm onSubmit={mockOnSubmit} isLoading={false} onReset={mockOnReset} />);

    // First click "New Complaint" to generate a case_id
    fireEvent.click(screen.getByRole('button', { name: /start new complaint/i }));

    // Now fill in complaint text
    fireEvent.change(screen.getByLabelText(/complaint text/i), { target: { value: 'Test complaint' } });
    fireEvent.click(screen.getByRole('button', { name: /analyze complaint/i }));

    expect(mockOnSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        case_id: expect.stringMatching(/^[0-9a-f-]+$/), // UUID format
        complaint_text: 'Test complaint',
        available_case_info: {},
      })
    );
  });

  it('disables form when loading', () => {
    render(<ComplaintForm onSubmit={mockOnSubmit} isLoading={true} onReset={mockOnReset} />);

    // When loading, the submit button is disabled (shows spinner)
    const submitBtn = document.querySelector('button[type="submit"]') as HTMLButtonElement;
    expect(submitBtn).toBeDisabled();
    expect(screen.getByLabelText(/case id/i)).toBeDisabled();
    expect(screen.getByLabelText(/complaint text/i)).toBeDisabled();
    expect(screen.getByLabelText(/available case information/i)).toBeDisabled();
  });

  it('calls onReset when New Complaint button clicked', () => {
    render(<ComplaintForm onSubmit={mockOnSubmit} isLoading={false} onReset={mockOnReset} />);

    fireEvent.change(screen.getByLabelText(/complaint text/i), { target: { value: 'TEST-001' } });
    fireEvent.click(screen.getByRole('button', { name: /start new complaint/i }));

    expect(mockOnReset).toHaveBeenCalled();
  });

  it('pre-fills form with initialData', () => {
    render(
      <ComplaintForm
        onSubmit={mockOnSubmit}
        isLoading={false}
        onReset={mockOnReset}
        initialData={{
          case_id: 'INIT-001',
          complaint_text: 'Initial complaint',
          available_case_info: '{"key": "value"}',
        }}
      />
    );

    expect(screen.getByLabelText(/case id/i)).toHaveValue('INIT-001');
    expect(screen.getByLabelText(/complaint text/i)).toHaveValue('Initial complaint');
    expect(screen.getByLabelText(/available case information/i)).toHaveValue('{"key": "value"}');
  });
});

describe('PriorityBadge', () => {
  it('renders each priority with correct styles', () => {
    const { unmount } = render(<PriorityBadge priority="P0" />);
    expect(screen.getByText('P0')).toBeInTheDocument();
    unmount();

    const { unmount: unmount1 } = render(<PriorityBadge priority="P1" />);
    expect(screen.getByText('P1')).toBeInTheDocument();
    unmount1();

    const { unmount: unmount2 } = render(<PriorityBadge priority="P2" />);
    expect(screen.getByText('P2')).toBeInTheDocument();
    unmount2();

    const { unmount: unmount3 } = render(<PriorityBadge priority="P3" />);
    expect(screen.getByText('P3')).toBeInTheDocument();
    unmount3();
  });

  it('applies size variants', () => {
    const { unmount } = render(<PriorityBadge priority="P0" size="sm" />);
    expect(screen.getByText('P0')).toBeInTheDocument();
    unmount();

    const { unmount: unmount1 } = render(<PriorityBadge priority="P0" size="md" />);
    expect(screen.getByText('P0')).toBeInTheDocument();
    unmount1();

    const { unmount: unmount2 } = render(<PriorityBadge priority="P0" size="lg" />);
    expect(screen.getByText('P0')).toBeInTheDocument();
    unmount2();
  });

  it('has accessible aria-label', () => {
    const { unmount } = render(<PriorityBadge priority="P1" />);
    expect(screen.getByText('P1')).toHaveAttribute('aria-label', 'Priority P1');
    unmount();
  });
});

describe('EntityList', () => {
  const mockEntities: Entity[] = [
    { type: 'ORDER_ID', value: 'ORD-123', source: 'complaint_text' },
    { type: 'PAYMENT_ID', value: 'PAY-456', source: 'available_case_info' },
    { type: 'AMOUNT', value: '2499', source: 'complaint_text' },
  ];

  it('renders entities in a table', () => {
    render(<EntityList entities={mockEntities} />);

    expect(screen.getByText('Order ID')).toBeInTheDocument();
    expect(screen.getByText('ORD-123')).toBeInTheDocument();
    // There are multiple "Complaint Text" sources, check for at least one
    expect(screen.getAllByText('Complaint Text').length).toBeGreaterThan(0);
    expect(screen.getByText('Payment ID')).toBeInTheDocument();
    expect(screen.getByText('PAY-456')).toBeInTheDocument();
    expect(screen.getByText('System Context')).toBeInTheDocument();
  });

  it('shows empty state when no entities', () => {
    render(<EntityList entities={[]} />);
    expect(screen.getByText('No entities extracted')).toBeInTheDocument();
  });
});

describe('MissingInformation', () => {
  it('shows missing info items', () => {
    render(
      <MissingInformation
        missingInfo={['Payment ID required', 'Order ID required']}
      />
    );

    expect(screen.getByText('Payment ID required')).toBeInTheDocument();
    expect(screen.getByText('Order ID required')).toBeInTheDocument();
  });

  it('shows success state when no missing info', () => {
    render(<MissingInformation missingInfo={[]} />);
    expect(screen.getByText('No missing information required')).toBeInTheDocument();
  });
});

describe('ErrorMessage', () => {
  it('renders structured error response', () => {
    const error = {
      error: 'VALIDATION_ERROR',
      message: 'Request validation failed',
      details: [
        { message: 'Field is required', code: 'VALIDATION_ERROR', field: 'case_id' },
      ],
    };

    render(<ErrorMessage error={error} />);

    expect(screen.getByText('Validation Error')).toBeInTheDocument();
    expect(screen.getByText('Request validation failed')).toBeInTheDocument();
    expect(screen.getByText('Field is required')).toBeInTheDocument();
    expect(screen.getByText('VALIDATION_ERROR')).toBeInTheDocument();
  });

  it('renders UNCLEAR_CATEGORY error', () => {
    const error = {
      error: 'UNCLEAR_CATEGORY',
      message: 'Cannot classify complaint',
      details: [{ message: 'UNCLEAR category', code: 'UNCLEAR_CATEGORY' }],
    };

    render(<ErrorMessage error={error} />);
    expect(screen.getByText('Unable to Classify')).toBeInTheDocument();
  });

  it('renders TECHNICAL_UNKNOWN_IMPACT error', () => {
    const error = {
      error: 'TECHNICAL_UNKNOWN_IMPACT',
      message: 'Unknown impact',
      details: [{ message: 'Impact unknown', code: 'TECHNICAL_UNKNOWN_IMPACT' }],
    };

    render(<ErrorMessage error={error} />);
    expect(screen.getByText('Unknown Technical Impact')).toBeInTheDocument();
  });

  it('renders string error', () => {
    render(<ErrorMessage error="Network error" />);
    expect(screen.getByText('Connection Failed')).toBeInTheDocument();
    expect(screen.getByText('Network error')).toBeInTheDocument();
  });

  it('calls onDismiss when dismiss button clicked', () => {
    const onDismiss = vi.fn();
    render(<ErrorMessage error={{ error: 'TEST', message: 'Test', details: [] }} onDismiss={onDismiss} />);

    fireEvent.click(screen.getByRole('button', { name: /dismiss/i }));
    expect(onDismiss).toHaveBeenCalled();
  });
});

describe('API utilities', () => {
  describe('parseAvailableCaseInfo', () => {
    it('parses valid JSON', () => {
      const result = parseAvailableCaseInfo('{"key": "value"}');
      expect(result.data).toEqual({ key: 'value' });
      expect(result.error).toBeNull();
    });

    it('handles empty string', () => {
      const result = parseAvailableCaseInfo('');
      expect(result.data).toEqual({});
      expect(result.error).toBeNull();
    });

    it('handles whitespace', () => {
      const result = parseAvailableCaseInfo('   ');
      expect(result.data).toEqual({});
      expect(result.error).toBeNull();
    });

    it('returns error for invalid JSON', () => {
      const result = parseAvailableCaseInfo('invalid');
      expect(result.data).toBeNull();
      expect(result.error).toContain('Invalid JSON');
    });

    it('returns error for non-object JSON', () => {
      const result = parseAvailableCaseInfo('["array"]');
      expect(result.data).toBeNull();
      expect(result.error).toBe('available_case_info must be a JSON object');
    });

    it('returns error for null JSON', () => {
      const result = parseAvailableCaseInfo('null');
      expect(result.data).toBeNull();
      expect(result.error).toBe('available_case_info must be a JSON object');
    });
  });

  describe('validateCaseInput', () => {
    it('returns no errors for valid input', () => {
      const input: CaseInput = {
        case_id: 'TEST-001',
        complaint_text: 'Test complaint',
        available_case_info: {},
      };
      const errors = validateCaseInput(input);
      expect(errors).toHaveLength(0);
    });

    it('returns error for empty case_id', () => {
      const input: CaseInput = {
        case_id: '',
        complaint_text: 'Test complaint',
        available_case_info: {},
      };
      const errors = validateCaseInput(input);
      expect(errors).toContain('Case ID is required');
    });

    it('returns error for whitespace case_id', () => {
      const input: CaseInput = {
        case_id: '   ',
        complaint_text: 'Test complaint',
        available_case_info: {},
      };
      const errors = validateCaseInput(input);
      expect(errors).toContain('Case ID is required');
    });

    it('returns error for empty complaint_text', () => {
      const input: CaseInput = {
        case_id: 'TEST-001',
        complaint_text: '',
        available_case_info: {},
      };
      const errors = validateCaseInput(input);
      expect(errors).toContain('Complaint text is required');
    });

    it('returns multiple errors', () => {
      const input: CaseInput = {
        case_id: '',
        complaint_text: '',
        available_case_info: {},
      };
      const errors = validateCaseInput(input);
      expect(errors).toHaveLength(2);
    });
  });
});