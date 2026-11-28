/** Error message component for displaying API errors */

import type { ErrorResponse } from '../types/triage';

interface ErrorMessageProps {
  error: ErrorResponse | string | null;
  onDismiss?: () => void;
}

const errorTypeStyles: Record<string, { bg: string; border: string; text: string; iconColor: string }> = {
  VALIDATION_ERROR: { bg: '#fef2f2', border: '#fecaca', text: '#991b1b', iconColor: '#ef4444' },
  UNCLEAR_CATEGORY: { bg: '#fef3c7', border: '#fde68a', text: '#92400e', iconColor: '#f59e0b' },
  TECHNICAL_UNKNOWN_IMPACT: { bg: '#fef3c7', border: '#fde68a', text: '#92400e', iconColor: '#f59e0b' },
  INTERNAL_ERROR: { bg: '#fef2f2', border: '#fecaca', text: '#991b1b', iconColor: '#ef4444' },
  NETWORK_ERROR: { bg: '#fef2f2', border: '#fecaca', text: '#991b1b', iconColor: '#ef4444' },
  DEFAULT: { bg: '#fef2f2', border: '#fecaca', text: '#991b1b', iconColor: '#ef4444' },
};

export function ErrorMessage({ error, onDismiss }: ErrorMessageProps) {
  if (!error) return null;

  const isStructured = typeof error === 'object' && error !== null && 'error' in error;
  const errorCode = isStructured ? (error as ErrorResponse).error : 'NETWORK_ERROR';
  const message = isStructured ? (error as ErrorResponse).message : (error as string);
  const details = isStructured ? (error as ErrorResponse).details : [];

  const style = errorTypeStyles[errorCode] || errorTypeStyles.DEFAULT;

  return (
    <div
      style={{
        ...styles.container,
        backgroundColor: style.bg,
        borderColor: style.border,
      }}
      role="alert"
      aria-live="assertive"
    >
      <div style={styles.content}>
        <div style={styles.iconWrapper}>
          <svg
            style={{ ...styles.icon, color: style.iconColor }}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
            aria-hidden="true"
          >
            <circle cx={12} cy={12} r={10} />
            <line x1={12} y1={8} x2={12} y2={12} />
            <line x1={12} y1={16} x2={12.01} y2={16} />
          </svg>
        </div>
        <div style={styles.textContainer}>
          <div style={{ ...styles.title, color: style.text }}>
            {getErrorTitle(errorCode)}
          </div>
          <div style={{ ...styles.message, color: style.text }}>{message}</div>
          {details.length > 0 && (
            <details style={styles.details}>
              <summary style={styles.summary}>Details</summary>
              <ul style={styles.detailsList}>
                {details.map((detail, index) => (
                  <li key={index} style={styles.detailItem}>
                    <code style={styles.detailCode}>{detail.code}</code>
                    <span>{detail.message}</span>
                    {detail.field && <span style={styles.detailField}>Field: {detail.field}</span>}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      </div>
      {onDismiss && (
        <button
          onClick={onDismiss}
          style={styles.dismissButton}
          aria-label="Dismiss error"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} style={styles.dismissIcon} aria-hidden="true">
            <line x1={18} y1={6} x2={6} y2={18} />
            <line x1={6} y1={6} x2={18} y2={18} />
          </svg>
        </button>
      )}
    </div>
  );
}

function getErrorTitle(code: string): string {
  switch (code) {
    case 'VALIDATION_ERROR':
      return 'Validation Error';
    case 'UNCLEAR_CATEGORY':
      return 'Unable to Classify';
    case 'TECHNICAL_UNKNOWN_IMPACT':
      return 'Unknown Technical Impact';
    case 'INTERNAL_ERROR':
      return 'Server Error';
    case 'NETWORK_ERROR':
      return 'Connection Failed';
    default:
      return 'Error';
  }
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    display: 'flex',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    gap: '12px',
    padding: '16px',
    borderRadius: '8px',
    borderWidth: '1px',
    borderStyle: 'solid',
    boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
  },
  content: {
    display: 'flex',
    alignItems: 'flex-start',
    gap: '12px',
    flex: 1,
    minWidth: 0,
  },
  iconWrapper: {
    flexShrink: 0,
    width: '24px',
    height: '24px',
    marginTop: '2px',
  },
  icon: {
    width: '100%',
    height: '100%',
  },
  textContainer: {
    flex: 1,
    minWidth: 0,
  },
  title: {
    fontWeight: 600,
    fontSize: '0.875rem',
    marginBottom: '4px',
  },
  message: {
    fontSize: '0.875rem',
    lineHeight: 1.5,
  },
  details: {
    marginTop: '12px',
    padding: '12px',
    backgroundColor: 'rgba(0,0,0,0.03)',
    borderRadius: '6px',
    fontSize: '0.8125rem',
  },
  summary: {
    cursor: 'pointer',
    fontWeight: 600,
    marginBottom: '8px',
    color: '#374151',
  },
  detailsList: {
    margin: 0,
    paddingLeft: '20px',
    listStyle: 'disc',
  },
  detailItem: {
    display: 'flex',
    alignItems: 'flex-start',
    gap: '8px',
    marginBottom: '6px',
    lineHeight: 1.5,
  },
  detailCode: {
    flexShrink: 0,
    fontSize: '0.75rem',
    backgroundColor: '#e5e7eb',
    padding: '1px 6px',
    borderRadius: '4px',
    color: '#374151',
  },
  detailField: {
    fontSize: '0.75rem',
    color: '#6b7280',
    fontStyle: 'italic',
  },
  dismissButton: {
    flexShrink: 0,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    width: '28px',
    height: '28px',
    border: 'none',
    backgroundColor: 'transparent',
    borderRadius: '4px',
    cursor: 'pointer',
    color: '#6b7280',
    transition: 'background-color 0.15s, color 0.15s',
  },
  dismissIcon: {
    width: '16px',
    height: '16px',
  },
};