/** Loading state component with spinner and message */

interface LoadingStateProps {
  message?: string;
  size?: 'sm' | 'md' | 'lg';
  fullScreen?: boolean;
}

export function LoadingState({ message = 'Processing...', size = 'md', fullScreen = false }: LoadingStateProps) {
  const spinnerStyles: Record<'sm' | 'md' | 'lg', { width: string; height: string; borderWidth: string }> = {
    sm: { width: '16px', height: '16px', borderWidth: '2px' },
    md: { width: '32px', height: '32px', borderWidth: '3px' },
    lg: { width: '48px', height: '48px', borderWidth: '4px' },
  };

  const spinner = spinnerStyles[size];

  const containerStyles: React.CSSProperties = fullScreen
    ? {
        position: 'fixed',
        inset: 0,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'rgba(255, 255, 255, 0.9)',
        zIndex: 1000,
        backdropFilter: 'blur(2px)',
      }
    : {
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '32px',
      };

  return (
    <div style={containerStyles} role="status" aria-live="polite" aria-label={message}>
      <div
        style={{
          ...styles.spinner,
          width: spinner.width,
          height: spinner.height,
          borderWidth: spinner.borderWidth,
        }}
        aria-hidden="true"
      />
      {message && <p style={{ ...styles.message, marginTop: size === 'sm' ? '8px' : '16px' }}>{message}</p>}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  spinner: {
    borderStyle: 'solid',
    borderColor: '#e5e7eb',
    borderTopColor: '#2563eb',
    borderRadius: '50%',
    animation: 'spin 1s linear infinite',
  },
  message: {
    margin: 0,
    color: '#6b7280',
    fontSize: '0.875rem',
    fontWeight: 500,
    textAlign: 'center',
  },
};