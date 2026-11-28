/** Demo case selector component populated from the synthetic complaint dataset */

import { useState, useCallback, useEffect } from 'react';
import type { DemoCase } from '../types/triage';
import { LoadingState } from './LoadingState';

interface DemoCaseSelectorProps {
  onSelectCase: (demoCase: DemoCase) => void;
  disabled?: boolean;
}

export function DemoCaseSelector({ onSelectCase, disabled = false }: DemoCaseSelectorProps) {
  const [cases, setCases] = useState<DemoCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);

  useEffect(() => {
    loadCases();
  }, []);

  const loadCases = async () => {
    try {
      const response = await fetch('/data/complaints.json');
      if (!response.ok) throw new Error('Failed to load demo cases');
      const data = await response.json();
      setCases(data.complaints);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load demo cases');
    } finally {
      setLoading(false);
    }
  };

  const handleSelect = useCallback(
    (caseId: string) => {
      const demoCase = cases.find(c => c.case_id === caseId);
      if (demoCase) {
        setSelectedCaseId(caseId);
        onSelectCase(demoCase);
      }
    },
    [cases, onSelectCase]
  );

  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    handleSelect(e.target.value);
  };

  if (loading) {
    return (
      <div style={styles.container}>
        <LoadingState size="sm" message="Loading demo cases..." />
      </div>
    );
  }

  if (error) {
    return (
      <div style={styles.error}>
        <p style={styles.errorText}>Failed to load demo cases: {error}</p>
      </div>
    );
  }

  // Group cases by category prefix for better UX
  const groupedCases = cases.reduce((acc, c) => {
    const prefix = c.case_id.split('-')[1] || 'OTHER';
    if (!acc[prefix]) acc[prefix] = [];
    acc[prefix].push(c);
    return acc;
  }, {} as Record<string, DemoCase[]>);

  const categoryLabels: Record<string, string> = {
    PAY: 'Payment Issues',
    DUP: 'Duplicate Payments',
    REF: 'Refund Delays',
    ORD: 'Order / Delivery',
    WRONG: 'Wrong / Damaged Items',
    SEC: 'Account / Security',
    TECH: 'Technical Issues',
    INV: 'Invoice / Billing',
    GEN: 'General Queries',
    UNC: 'Unclear',
  };

  return (
    <div style={styles.container}>
      <label htmlFor="demo-case-select" style={styles.label}>
        Demo Scenarios
      </label>
      <select
        id="demo-case-select"
        value={selectedCaseId || ''}
        onChange={handleChange}
        disabled={disabled || cases.length === 0}
        style={styles.select}
        aria-label="Select a demo case to populate the form"
      >
        <option value="">— Select a demo scenario —</option>
        {Object.entries(groupedCases)
          .sort(([a], [b]) => a.localeCompare(b))
          .map(([prefix, groupCases]) => (
            <optgroup key={prefix} label={categoryLabels[prefix] || prefix}>
              {groupCases
                .sort((a, b) => a.case_id.localeCompare(b.case_id))
                .map(c => (
                  <option key={c.case_id} value={c.case_id}>
                    {c.case_id}: {c.complaint_text.slice(0, 60)}{c.complaint_text.length > 60 ? '…' : ''}
                  </option>
                ))}
            </optgroup>
          ))}
      </select>
      {selectedCaseId && (
        <p style={styles.selectedHint}>
          Loaded: <strong>{selectedCaseId}</strong> — Click "Analyze Complaint" to run triage.
        </p>
      )}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    display: 'flex',
    flexDirection: 'column',
    gap: '8px',
  },
  label: {
    fontSize: '0.8125rem',
    fontWeight: 500,
    color: '#374151',
  },
  select: {
    padding: '10px 12px',
    fontSize: '0.875rem',
    border: '1px solid #d1d5db',
    borderRadius: '6px',
    backgroundColor: '#fff',
    color: '#1f2937',
    cursor: 'pointer',
    transition: 'border-color 0.15s',
  },
  selectedHint: {
    margin: 0,
    fontSize: '0.75rem',
    color: '#2563eb',
    lineHeight: 1.5,
  },
  error: {
    padding: '12px',
    backgroundColor: '#fef2f2',
    border: '1px solid #fecaca',
    borderRadius: '6px',
  },
  errorText: {
    margin: 0,
    fontSize: '0.8125rem',
    color: '#991b1b',
  },
};