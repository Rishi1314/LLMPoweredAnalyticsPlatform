import { useEffect, useState } from 'react';
import { fetchHealth } from '../hooks/useApi';
import { HealthResponse } from '../types';

export function HealthBar() {
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    const check = async () => setHealth(await fetchHealth());
    check();
    const id = setInterval(check, 10_000);
    return () => clearInterval(id);
  }, []);

  const status = health?.status ?? 'unknown';

  return (
    <div className="header-status">
      <div className="status-pill">
        <div className={`status-dot ${status}`} />
        <span>{status === 'ok' ? 'ALL SYSTEMS OK' : status === 'degraded' ? 'DEGRADED' : 'CHECKING…'}</span>
      </div>
      {health && (
        <>
          <div className="status-pill">
            <div className={`status-dot ${health.postgres ? 'ok' : 'degraded'}`} />
            <span>PG</span>
          </div>
          <div className="status-pill">
            <div className={`status-dot ${health.redis ? 'ok' : 'degraded'}`} />
            <span>REDIS</span>
          </div>
          <div className="status-pill">
            <div className={`status-dot ${health.classifier ? 'ok' : 'degraded'}`} />
            <span>CLF</span>
          </div>
        </>
      )}
    </div>
  );
}
