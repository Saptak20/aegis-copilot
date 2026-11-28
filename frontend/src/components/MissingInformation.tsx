/** Missing information component showing actionable information gaps */

interface MissingInformationProps {
  missingInfo: string[];
}

export function MissingInformation({ missingInfo }: MissingInformationProps) {
  if (!missingInfo.length) {
    return (
      <div style={styles.emptyState}>
        <svg
          style={styles.checkIcon}
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          aria-hidden="true"
        >
          <circle cx={12} cy={12} r={10} />
          <path d="M8 12l2 2 4-4" />
        </svg>
        <p style={styles.emptyText}>No missing information required</p>
      </div>
    );
  }

  return (
    <div style={styles.container}>
      <ul style={styles.list} role="list" aria-label="Missing information items">
        {missingInfo.map((item, index) => (
          <li key={index} style={styles.listItem}>
            <span style={styles.bullet} aria-hidden="true" />
            <span style={styles.text}>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    marginTop: '4px',
  },
  emptyState: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    padding: '24px',
    textAlign: 'center',
    backgroundColor: '#dcfce7',
    borderRadius: '8px',
    border: '1px solid #86efac',
  },
  checkIcon: {
    width: '32px',
    height: '32px',
    color: '#166534',
    marginBottom: '8px',
    flexShrink: 0,
  },
  emptyText: {
    margin: 0,
    color: '#166534',
    fontSize: '0.875rem',
    fontWeight: 500,
  },
  list: {
    margin: 0,
    padding: 0,
    listStyle: 'none',
    display: 'flex',
    flexDirection: 'column',
    gap: '8px',
  },
  listItem: {
    display: 'flex',
    alignItems: 'flex-start',
    gap: '10px',
    padding: '10px 12px',
    backgroundColor: '#fef3c7',
    border: '1px solid #fcd34d',
    borderRadius: '8px',
    color: '#92400e',
    fontSize: '0.875rem',
    lineHeight: 1.5,
  },
  bullet: {
    flexShrink: 0,
    width: '6px',
    height: '6px',
    borderRadius: '50%',
    backgroundColor: '#f59e0b',
    marginTop: '6px',
  },
  text: {
    flex: 1,
  },
};