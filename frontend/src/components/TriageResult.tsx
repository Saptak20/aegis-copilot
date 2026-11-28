/** Triage result display component showing all fields from backend response */

import type { TriageResult, IssueCategory } from '../types/triage';
import { PriorityBadge } from './PriorityBadge';
import { EntityList } from './EntityList';
import { MissingInformation } from './MissingInformation';

interface TriageResultProps {
  result: TriageResult;
}

const categoryLabels: Record<IssueCategory, string> = {
  PAYMENT_ISSUE: 'Payment Issue',
  DUPLICATE_PAYMENT: 'Duplicate Payment',
  REFUND_DELAY: 'Refund Delay',
  ORDER_STATUS_OR_DELIVERY: 'Order Status / Delivery',
  WRONG_OR_DAMAGED_ITEM: 'Wrong / Damaged Item',
  ACCOUNT_OR_SECURITY: 'Account / Security',
  TECHNICAL_ISSUE: 'Technical Issue',
  INVOICE_OR_BILLING: 'Invoice / Billing',
  GENERAL_QUERY: 'General Query',
  UNCLEAR: 'Unclear',
};

const categoryIcons: Record<IssueCategory, React.ReactNode> = {
  PAYMENT_ISSUE: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <rect x={2} y={4} width={20} height={16} rx={2} />
      <line x1={2} y1={10} x2={22} y2={10} />
      <line x1={10} y1={4} x2={10} y2={20} />
    </svg>
  ),
  DUPLICATE_PAYMENT: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <rect x={2} y={4} width={8} height={16} rx={1} />
      <rect x={14} y={4} width={8} height={16} rx={1} />
    </svg>
  ),
  REFUND_DELAY: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <path d="M12 5v14M19 12H5" />
      <path d="M21 12a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 16" />
    </svg>
  ),
  ORDER_STATUS_OR_DELIVERY: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <path d="M21 10V6a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v8" />
      <path d="M12 18h.01" />
      <path d="M16 14h.01" />
      <path d="M20 18h.01" />
      <path d="M20 10c0 1.1-.9 2-2 2" />
      <path d="M12 10a2 2 0 0 1-2-2" />
    </svg>
  ),
  WRONG_OR_DAMAGED_ITEM: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <rect x={2} y={3} width={20} height={14} rx={2} />
      <path d="M8 10h8M12 17v-7" />
    </svg>
  ),
  ACCOUNT_OR_SECURITY: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    </svg>
  ),
  TECHNICAL_ISSUE: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <rect x={2} y={3} width={20} height={14} rx={2} />
      <path d="M6 8h12M10 16h4" />
    </svg>
  ),
  INVOICE_OR_BILLING: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1={16} y1={13} x2={8} y2={13} />
      <line x1={16} y1={17} x2={8} y2={17} />
      <polyline points="10 9 9 9 8 9" />
    </svg>
  ),
  GENERAL_QUERY: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <circle cx={12} cy={12} r={10} />
      <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" />
      <line x1={12} y1={17} x2={12.01} y2={17} />
    </svg>
  ),
  UNCLEAR: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      <circle cx={12} cy={12} r={10} />
      <line x1={12} y1={8} x2={12} y2={12} />
      <line x1={12} y1={16} x2={12.01} y2={16} />
    </svg>
  ),
};

export function TriageResult({ result }: TriageResultProps) {
  const categoryLabel = categoryLabels[result.issue_category] || result.issue_category;
  const categoryIcon = categoryIcons[result.issue_category];

  return (
    <div style={styles.container} role="region" aria-label="Triage results">
      <div style={styles.header}>
        <div style={styles.categorySection}>
          <div style={styles.categoryIconWrapper}>
            {categoryIcon}
          </div>
          <div>
            <h2 style={styles.categoryTitle}>{categoryLabel}</h2>
            <div style={styles.categoryMeta}>
              <span style={styles.categoryCode}>{result.issue_category}</span>
            </div>
          </div>
        </div>
        <div style={styles.priorityWrapper}>
          <PriorityBadge priority={result.priority} size="lg" />
        </div>
      </div>

      <div style={styles.divider} />

      <div style={styles.section}>
        <h3 style={styles.sectionTitle}>Summary</h3>
        <p style={styles.summaryText}>{result.summary}</p>
      </div>

      <div style={styles.divider} />

      <div style={styles.section}>
        <h3 style={styles.sectionTitle}>Extracted Entities</h3>
        <EntityList entities={result.entities} />
      </div>

      <div style={styles.divider} />

      <div style={styles.section}>
        <h3 style={styles.sectionTitle}>Missing Information</h3>
        <MissingInformation missingInfo={result.missing_information} />
      </div>
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    backgroundColor: '#fff',
    border: '1px solid #e5e7eb',
    borderRadius: '12px',
    boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
  },
  header: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: '20px 24px',
    backgroundColor: '#f9fafb',
    borderBottom: '1px solid #e5e7eb',
  },
  categorySection: {
    display: 'flex',
    alignItems: 'center',
    gap: '14px',
  },
  categoryIconWrapper: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    width: '48px',
    height: '48px',
    backgroundColor: '#fff',
    border: '1px solid #e5e7eb',
    borderRadius: '10px',
    color: '#2563eb',
  },
  categoryTitle: {
    margin: 0,
    fontSize: '1.125rem',
    fontWeight: 600,
    color: '#1f2937',
  },
  categoryMeta: {
    marginTop: '4px',
  },
  categoryCode: {
    fontSize: '0.75rem',
    color: '#6b7280',
    fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
  },
  priorityWrapper: {
    flexShrink: 0,
  },
  divider: {
    borderTop: '1px solid #e5e7eb',
    margin: '8px 0',
  },
  section: {
    padding: '20px 24px',
    marginTop: '8px',
  },
  sectionTitle: {
    margin: '0 0 12px',
    fontSize: '0.875rem',
    fontWeight: 600,
    color: '#374151',
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
  },
  summaryText: {
    margin: 0,
    fontSize: '0.9375rem',
    lineHeight: 1.6,
    color: '#1f2937',
    wordWrap: 'break-word',
    overflowWrap: 'break-word',
  },
};