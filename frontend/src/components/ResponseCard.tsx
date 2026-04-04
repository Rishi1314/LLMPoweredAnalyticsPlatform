import { QueryRecord } from '../types';

interface Props { record: QueryRecord; }

function timeColor(ms: number) {
  if (ms < 50) return 'fast';
  if (ms < 300) return 'medium';
  return 'slow';
}

export function ResponseCard({ record }: Props) {
  const { response, responseTimeMs } = record;

  return (
    <div className="response-card">
      <div className="response-card-header">
        <span className="response-query-text" title={response.query}>
          {response.query}
        </span>
        <div className="response-badges">
          <span className={`badge badge-${response.cache_hit ? 'cache-hit' : 'cache-miss'}`}>
            {response.cache_hit ? 'HIT' : 'MISS'}
          </span>
          <span className={`badge badge-${response.route}`}>
            {response.route.toUpperCase()}
          </span>
          <span className={`badge badge-${response.classification}`}>
            {response.classification}
          </span>
        </div>
      </div>

      <div className="response-card-body">
  <p className="response-answer" style={{ minHeight: '40px' }}>{response.answer}</p>
  <div className="conf-bar">
    <div className="conf-bar-fill" style={{ width: `${response.confidence * 100}%` }} />
  </div>
</div>

      <div className="response-card-footer">
        <span className="response-meta">
          conf {(response.confidence * 100).toFixed(0)}% &nbsp;·&nbsp;{' '}
          {new Date(record.timestamp).toLocaleTimeString()}
        </span>
        <span className={`response-time ${timeColor(responseTimeMs)}`}>
          {responseTimeMs}ms
        </span>
      </div>
    </div>
  );
}
