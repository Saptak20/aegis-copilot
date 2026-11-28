/** Backend status indicator component */

import { useState, useEffect, useCallback } from 'react';
import { checkHealth } from '../services/triageApi';

type BackendStatus = 'checking' | 'connected' | 'disconnected';

interface BackendStatusProps {
  pollInterval?: number;
}

export function BackendStatus({ pollInterval = 30000 }: BackendStatusProps) {
  const [status, setStatus] = useState<BackendStatus>('checking');
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const [error, setError] = useState<string | null>(null);

  const check = useCallback(async () => {
    try {
      const response = await checkHealth();
      if (response.status === 'healthy' && response.service === 'aegis-triage-agent') {
        setStatus('connected');
        setError(null);
      } else {
        setStatus('disconnected');
        setError('Unexpected health response');
      }
    } catch (e) {
      setStatus('disconnected');
      setError(e instanceof Error ? e.message : 'Connection failed');
    } finally {
      setLastChecked(new Date());
    }
  }, []);

  useEffect(() => {
    check();
    const interval = setInterval(check, pollInterval);
    return () => clearInterval(interval);
  }, [check, pollInterval]);

  const statusConfig: Record<BackendStatus, { label: string; color: string; bg: string; border: string }> = {
    checking: { label: 'Checking', color: '#92400e', bg: '#fef3c7', border: '#fde68a' },
    connected: { label: 'Connected', color: '#166534', bg: '#dcfce7', border: '#86efac' },
    disconnected: { label: 'Disconnected', color: '#991b1b', bg: '#fef2f2', border: '#fecaca' },
  };

  const config = statusConfig[status];

  return (
    <div style={styles.container} title={error || undefined}>
      <span
        style={{
          ...styles.indicator,
          backgroundColor: config.bg,
          borderColor: config.border,
        }}
        aria-label={`Backend status: ${config.label}`}
      >
        <span
          style={{
            ...styles.dot,
            backgroundColor: status === 'connected' ? '#22c55e' : status === 'checking' ? '#f59e0b' : '#ef4444',
            animation: status === 'checking' ? 'pulse 1.5s ease-in-out infinite' : 'none',
          }}
          aria-hidden="true"
        />
        <span style={{ ...styles.text, color: config.color }}>
          {config.label}
        </span>
      </span>
      {lastChecked && (
        <span style={styles.lastChecked}>
          Last checked: {lastChecked.toLocaleTimeString()}
        </span>
      )}
      {status === 'disconnected' && error && (
        <span style={{ ...styles.errorText, color: config.color }}>
          {error}
        </span>
      )}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
  },
  indicator: {
    display: 'inline-flex',
    alignItems: 'center',
    gap: '6px',
    padding: '6px 10px',
    borderRadius: '9999px',
    borderWidth: '1px',
    borderStyle: 'solid',
    fontSize: '0.75rem',
    fontWeight: 500,
  },
  dot: {
    width: '8px',
    height: '8px',
    borderRadius: '50%',
    flexShrink: 0,
  },
  text: {
    lineHeight: 1,
  },
  lastChecked: {
    fontSize: '0.75rem',
    color: '#6b7280',
  },
  errorText: {
    fontSize: '0.75rem',
    fontWeight: 500,
  },
};