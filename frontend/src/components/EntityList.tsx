/** Entity list component showing extracted entities with provenance */

import type { Entity, EntitySource } from '../types/triage';

interface EntityListProps {
  entities: Entity[];
}

const sourceLabels: Record<EntitySource, { label: string; color: string; bg: string }> = {
  complaint_text: { label: 'Complaint Text', color: '#1e40af', bg: '#dbeafe' },
  available_case_info: { label: 'System Context', color: '#166534', bg: '#dcfce7' },
};

const entityTypeLabels: Record<string, string> = {
  ORDER_ID: 'Order ID',
  PAYMENT_ID: 'Payment ID',
  CUSTOMER_ID: 'Customer ID',
  TRANSACTION_ID: 'Transaction ID',
  INVOICE_ID: 'Invoice ID',
  PRODUCT_ID: 'Product ID',
  AMOUNT: 'Amount',
  CURRENCY: 'Currency',
  PAYMENT_STATUS: 'Payment Status',
  ORDER_STATUS: 'Order Status',
  DATE: 'Date',
  TIME: 'Time',
  QUANTITY: 'Quantity',
};

export function EntityList({ entities }: EntityListProps) {
  if (!entities.length) {
    return (
      <div style={styles.emptyState}>
        <p style={styles.emptyText}>No entities extracted</p>
      </div>
    );
  }

  return (
    <div style={styles.container}>
      <table style={styles.table} aria-label="Extracted entities">
        <thead>
          <tr style={styles.headerRow}>
            <th style={styles.headerCell}>Type</th>
            <th style={styles.headerCell}>Value</th>
            <th style={styles.headerCell}>Source</th>
          </tr>
        </thead>
        <tbody>
          {entities.map((entity, index) => {
            const sourceInfo = sourceLabels[entity.source];
            const typeLabel = entityTypeLabels[entity.type] || entity.type;
            return (
              <tr key={index} style={styles.row}>
                <td style={styles.cell}>
                  <span style={styles.typeBadge}>{typeLabel}</span>
                </td>
                <td style={styles.cell}>
                  <code style={styles.valueCode}>{entity.value}</code>
                </td>
                <td style={styles.cell}>
                  <span
                    style={{
                      ...styles.sourceBadge,
                      backgroundColor: sourceInfo.bg,
                      color: sourceInfo.color,
                      borderColor: sourceInfo.color,
                    }}
                  >
                    {sourceInfo.label}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    overflowX: 'auto',
    marginTop: '4px',
  },
  table: {
    width: '100%',
    borderCollapse: 'collapse',
    fontSize: '0.875rem',
  },
  headerRow: {
    backgroundColor: '#f9fafb',
  },
  headerCell: {
    padding: '8px 12px',
    textAlign: 'left',
    fontWeight: 600,
    color: '#374151',
    borderBottom: '1px solid #e5e7eb',
    fontSize: '0.75rem',
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
  },
  row: {
    borderBottom: '1px solid #f3f4f6',
  },
  cell: {
    padding: '10px 12px',
    verticalAlign: 'middle',
  },
  typeBadge: {
    display: 'inline-block',
    padding: '2px 8px',
    backgroundColor: '#e5e7eb',
    color: '#374151',
    borderRadius: '4px',
    fontSize: '0.75rem',
    fontWeight: 500,
  },
  valueCode: {
    fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
    fontSize: '0.8125rem',
    color: '#1f2937',
    backgroundColor: '#f9fafb',
    padding: '2px 6px',
    borderRadius: '4px',
    border: '1px solid #e5e7eb',
  },
  sourceBadge: {
    display: 'inline-flex',
    alignItems: 'center',
    padding: '2px 8px',
    borderRadius: '9999px',
    fontSize: '0.6875rem',
    fontWeight: 500,
    borderWidth: '1px',
    borderStyle: 'solid',
    textTransform: 'capitalize',
  },
  emptyState: {
    padding: '24px',
    textAlign: 'center',
    backgroundColor: '#f9fafb',
    borderRadius: '8px',
    border: '1px dashed #d1d5db',
  },
  emptyText: {
    margin: 0,
    color: '#9ca3af',
    fontSize: '0.875rem',
  },
};