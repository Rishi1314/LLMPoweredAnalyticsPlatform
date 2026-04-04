import { useState, useRef, useCallback } from 'react';
import { useQuery } from './hooks/useApi';
import { HealthBar } from './components/HealthBar';
import { ResponseCard } from './components/ResponseCard';
import { MetricsPanel } from './components/MetricsPanel';
import { QueryRecord } from './types';
import './index.css';

const EXAMPLES = [
  'Show me portfolio P-0042',
  'Top 5 best performing portfolios',
  'What is the AAPL price?',
  'Average Sharpe ratio across all portfolios',
  'Which portfolios are overexposed to tech sector risk?',
  'Compare technology vs healthcare portfolio performance',
];

let idCounter = 0;

export default function App() {
  const [input, setInput] = useState('');
  const [records, setRecords] = useState<QueryRecord[]>([]);
  const { submitQuery, loading, error } = useQuery();
  const feedRef = useRef<HTMLDivElement>(null);

  const handleSubmit = useCallback(async (query: string) => {
    const q = query.trim();
    if (!q || loading) return;
    setInput('');
    const result = await submitQuery(q);
    if (result) {
      const record: QueryRecord = {
        id: ++idCounter,
        query: q,
        response: result.response,
        responseTimeMs: result.responseTimeMs,
        timestamp: new Date(),
      };
      setRecords(prev => [record, ...prev]);
      setTimeout(() => feedRef.current?.scrollTo({ top: 0, behavior: 'smooth' }), 50);
    }
  }, [loading, submitQuery]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(input);
    }
  };

  return (
    <div className="app">
      <header className="header">
        <div className="header-logo">
          <div className="header-logo-dot" />
          LLM Analytics Platform
        </div>
        <HealthBar />
      </header>

      <div className="main">
        {/* Left: query + feed */}
        <div className="left-panel">
          <div className="query-section">
            <div className="query-label">Query</div>
            {error && <div className="error-banner">⚠ {error}</div>}
            <div className="query-input-wrap">
              <textarea
                className="query-input"
                placeholder="Ask anything about your analytics data…"
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                rows={3}
              />
              <button
                className="query-submit"
                onClick={() => handleSubmit(input)}
                disabled={loading || !input.trim()}
              >
                {loading ? '…' : 'RUN →'}
              </button>
            </div>
            <div className="example-queries">
              {EXAMPLES.map(ex => (
                <button
                  key={ex}
                  className="example-chip"
                  onClick={() => handleSubmit(ex)}
                  disabled={loading}
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>

          <div className="feed" ref={feedRef}>
            {loading && (
              <div className="loading-card">
                <div className="loading-dots">
                  <span /><span /><span />
                </div>
                <span className="loading-text">Routing query…</span>
              </div>
            )}

            {!loading && records.length === 0 && (
              <div className="feed-empty">
                <div className="feed-empty-icon">⬡</div>
                <div className="feed-empty-text">Run a query to see results</div>
              </div>
            )}

            {records.map(record => (
              <ResponseCard key={record.id} record={record} />
            ))}
          </div>
        </div>

        {/* Right: metrics */}
        <div className="right-panel">
          <MetricsPanel records={records} />
        </div>
      </div>
    </div>
  );
}