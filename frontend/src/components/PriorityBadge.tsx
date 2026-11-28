/** Priority badge component with distinct visual styles for each priority level */

import type { Priority } from '../types/triage';

interface PriorityBadgeProps {
  priority: Priority;
  size?: 'sm' | 'md' | 'lg';
}

const priorityStyles: Record<Priority, { bg: string; text: string; border: string }> = {
  P0: { bg: '#fee2e2', text: '#991b1b', border: '#ef4444' },    // Red - Critical
  P1: { bg: '#ffedd5', text: '#9a3412', border: '#f97316' },     // Orange - High
  P2: { bg: '#fef3c7', text: '#92400e', border: '#f59e0b' },     // Amber - Medium
  P3: { bg: '#dcfce7', text: '#166534', border: '#22c55e' },     // Green - Low
};

const sizeStyles: Record<'sm' | 'md' | 'lg', { px: string; py: string; fontSize: string; fontWeight: number }> = {
  sm: { px: '6px', py: '2px', fontSize: '0.625rem', fontWeight: 600 },
  md: { px: '10px', py: '4px', fontSize: '0.75rem', fontWeight: 600 },
  lg: { px: '14px', py: '6px', fontSize: '0.875rem', fontWeight: 700 },
};

export function PriorityBadge({ priority, size = 'md' }: PriorityBadgeProps) {
  const colors = priorityStyles[priority];
  const sizeStyle = sizeStyles[size];

  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: colors.bg,
        color: colors.text,
        border: `1px solid ${colors.border}`,
        borderRadius: '9999px',
        padding: `${sizeStyle.py} ${sizeStyle.px}`,
        fontSize: sizeStyle.fontSize,
        fontWeight: sizeStyle.fontWeight,
        textTransform: 'uppercase',
        letterSpacing: '0.05em',
        whiteSpace: 'nowrap',
      }}
      aria-label={`Priority ${priority}`}
    >
      {priority}
    </span>
  );
}