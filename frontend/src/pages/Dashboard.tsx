/** Main dashboard page component */

import { useState, useCallback } from 'react';
import { ComplaintForm } from '../components/ComplaintForm';
import { TriageResult } from '../components/TriageResult';
import { ErrorMessage } from '../components/ErrorMessage';
import { DemoCaseSelector } from '../components/DemoCaseSelector';
import { BackendStatus } from '../components/BackendStatus';
import { LoadingState } from '../components/LoadingState';
import { submitTriage, ApiError } from '../services/triageApi';
import type { CaseInput, TriageResult as TriageResultType, FormState, DemoCase } from '../types/triage';

export function Dashboard() {
  const [result, setResult] = useState<TriageResultType | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [formData, setFormData] = useState<FormState | null>(null);

  const handleSubmit = useCallback(async (input: CaseInput) => {
    setIsLoading(true);
    setError(null);
    setResult(null);

    try {
      const triageResult = await submitTriage(input);
      setResult(triageResult);
    } catch (e) {
      if (e instanceof ApiError) {
        setError(e.errorResponse || e.message);
      } else {
        setError(e instanceof Error ? e.message : 'An unexpected error occurred');
      }
    } finally {
      setIsLoading(false);
    }
  }, []);

  const handleSelectDemoCase = useCallback((demoCase: DemoCase) => {
    setFormData({
      case_id: demoCase.case_id,
      complaint_text: demoCase.complaint_text,
      available_case_info: JSON.stringify(demoCase.available_case_info, null, 2),
      available_case_info_parsed: demoCase.available_case_info,
      available_case_info_error: null,
    });
  }, []);

  const handleReset = useCallback(() => {
    setResult(null);
    setError(null);
    setFormData(null);
  }, []);

  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <div style={styles.headerLeft}>
          <h1 style={styles.title}>AEGIS — Triage Agent</h1>
          <p style={styles.subtitle}>Complaint Classification & Priority Assignment</p>
        </div>
        <BackendStatus />
      </header>

      <main style={styles.main}>
        <div style={styles.grid} className="dashboard-grid">
          <section style={styles.formSection} aria-labelledby="form-heading">
            <h2 id="form-heading" style={styles.sectionTitle}>
              Submit Complaint
            </h2>

            <DemoCaseSelector onSelectCase={handleSelectDemoCase} disabled={isLoading} />

            <ComplaintForm
              onSubmit={handleSubmit}
              isLoading={isLoading}
              initialData={formData || undefined}
              onReset={handleReset}
            />
          </section>

          <section style={styles.resultSection} aria-labelledby="result-heading">
            <div style={styles.resultHeader}>
              <h2 id="result-heading" style={styles.sectionTitle}>
                Triage Result
              </h2>
              {result && (
                <button
                  onClick={handleReset}
                  style={styles.clearButton}
                  aria-label="Clear result"
                >
                  Clear
                </button>
              )}
            </div>

            {isLoading && !result && !error && (
              <div style={styles.loadingWrapper}>
                <LoadingState message="Analyzing complaint..." size="md" />
              </div>
            )}

            {error && (
              <ErrorMessage
                error={error instanceof ApiError ? (error.errorResponse || error.message) : (error as string)}
              />
            )}

            {result && <TriageResult key={result.issue_category} result={result} />}

            {!result && !error && !isLoading && (
              <div style={styles.emptyState}>
                <svg
                  style={styles.emptyIcon}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.5}
                  aria-hidden="true"
                >
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                  <polyline points="14 2 14 8 20 8" />
                  <line x1={16} y1={13} x2={8} y2={13} />
                  <line x1={16} y1={17} x2={8} y2={17} />
                  <polyline points="10 9 9 9 8 9" />
                </svg>
                <p style={styles.emptyText}>Submit a complaint to see the triage result</p>
              </div>
            )}
          </section>
        </div>
      </main>

      <footer style={styles.footer}>
        <p style={styles.footerText}>
          AEGIS Triage Agent — Powered by FastAPI backend
        </p>
      </footer>
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  page: {
    minHeight: '100vh',
    display: 'flex',
    flexDirection: 'column',
    backgroundColor: '#f3f4f6',
  },
  header: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: '20px 24px',
    backgroundColor: '#fff',
    borderBottom: '1px solid #e5e7eb',
    boxShadow: '0 1px 2px rgba(0,0,0,0.03)',
  },
  headerLeft: {},
  title: {
    margin: 0,
    fontSize: '1.5rem',
    fontWeight: 700,
    color: '#111827',
    letterSpacing: '-0.02em',
  },
  subtitle: {
    margin: '4px 0 0',
    fontSize: '0.875rem',
    color: '#6b7280',
    fontWeight: 400,
  },
  main: {
    flex: 1,
    padding: '24px',
    maxWidth: '1200px',
    width: '100%',
    margin: '0 auto',
    boxSizing: 'border-box',
  },
  grid: {
    display: 'grid',
    gridTemplateColumns: '1fr',
    gap: '24px',
  },
  formSection: {
    backgroundColor: '#fff',
    border: '1px solid #e5e7eb',
    borderRadius: '12px',
    padding: '24px',
    boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
    height: 'fit-content',
  },
  resultSection: {
    backgroundColor: '#fff',
    border: '1px solid #e5e7eb',
    borderRadius: '12px',
    padding: '24px',
    boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
    display: 'flex',
    flexDirection: 'column',
  },
  resultHeader: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: '16px',
    paddingBottom: '16px',
    borderBottom: '1px solid #e5e7eb',
  },
  sectionTitle: {
    margin: 0,
    fontSize: '1rem',
    fontWeight: 600,
    color: '#1f2937',
  },
  clearButton: {
    padding: '6px 12px',
    fontSize: '0.8125rem',
    fontWeight: 500,
    color: '#6b7280',
    backgroundColor: 'transparent',
    border: '1px solid #d1d5db',
    borderRadius: '6px',
    cursor: 'pointer',
    transition: 'background-color 0.15s, color 0.15s',
  },
  loadingWrapper: {
    flex: 1,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
  },
  emptyState: {
    flex: 1,
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    textAlign: 'center',
    padding: '48px 24px',
    color: '#9ca3af',
  },
  emptyIcon: {
    width: '64px',
    height: '64px',
    marginBottom: '16px',
    opacity: 0.5,
  },
  emptyText: {
    margin: 0,
    fontSize: '1rem',
    color: '#9ca3af',
  },
  footer: {
    padding: '16px 24px',
    textAlign: 'center',
    borderTop: '1px solid #e5e7eb',
    backgroundColor: '#fff',
    marginTop: 'auto',
  },
  footerText: {
    margin: 0,
    fontSize: '0.75rem',
    color: '#9ca3af',
  },
};