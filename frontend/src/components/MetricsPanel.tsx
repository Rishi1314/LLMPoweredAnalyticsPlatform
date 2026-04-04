import { useMemo } from 'react';
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer
} from 'recharts';
import { QueryRecord } from '../types';

interface Props { records: QueryRecord[]; }

export function MetricsPanel({ records }: Props) {
  const stats = useMemo(() => {
    const total = records.length;
    const hits = records.filter(r => r.response.cache_hit).length;
    const dbCount = records.filter(r => r.response.route === 'db').length;
    const llmCount = records.filter(r => r.response.route === 'llm').length;
    const avgMs = total > 0
      ? Math.round(records.reduce((s, r) => s + r.responseTimeMs, 0) / total)
      : 0;
    const hitRate = total > 0 ? Math.round((hits / total) * 100) : 0;
    return { total, hits, dbCount, llmCount, avgMs, hitRate };
  }, [records]);

  const chartData = useMemo(() => {
    return records.slice(-20).map((r, i) => ({
      i: i + 1,
      ms: r.responseTimeMs,
      hit: r.response.cache_hit ? 1 : 0,
    }));
  }, [records]);

  const dbPct = stats.total > 0 ? (stats.dbCount / stats.total) * 100 : 0;
  const llmPct = stats.total > 0 ? (stats.llmCount / stats.total) * 100 : 0;

  return (
    <>
      {/* System health */}
      <div className="panel-section">
        <div className="panel-section-title">Session Stats</div>
        <div className="stats-grid">
          <div className="stat-box">
            <div className="stat-value white">{stats.total}</div>
            <div className="stat-label">Queries</div>
          </div>
          <div className="stat-box">
            <div className="stat-value green">{stats.hitRate}%</div>
            <div className="stat-label">Cache Hit</div>
          </div>
          <div className="stat-box">
            <div className="stat-value blue">{stats.avgMs}ms</div>
            <div className="stat-label">Avg Latency</div>
          </div>
          <div className="stat-box">
            <div className="stat-value orange">{stats.llmCount}</div>
            <div className="stat-label">LLM Calls</div>
          </div>
        </div>
      </div>

      {/* Latency chart */}
      <div className="panel-section">
        <div className="panel-section-title">Response Time (last 20)</div>
        <div className="chart-wrap">
          {chartData.length === 0 ? (
            <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-dim)', fontSize: 11 }}>
              No data yet
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
                <XAxis dataKey="i" tick={{ fontSize: 9, fill: 'var(--text-dim)' }} tickLine={false} axisLine={false} />
                <YAxis tick={{ fontSize: 9, fill: 'var(--text-dim)' }} tickLine={false} axisLine={false} />
                <Tooltip
                  contentStyle={{ background: 'var(--surface2)', border: '1px solid var(--border)', borderRadius: 6, fontSize: 11, fontFamily: 'var(--font-mono)' }}
                  labelStyle={{ color: 'var(--text-muted)' }}
                  itemStyle={{ color: 'var(--accent)' }}
                  formatter={(v: number) => [`${v}ms`, 'latency']}
                />
                <Line
                  type="monotone"
                  dataKey="ms"
                  stroke="var(--accent)"
                  strokeWidth={1.5}
                  dot={{ fill: 'var(--accent)', r: 2, strokeWidth: 0 }}
                  activeDot={{ r: 4, fill: 'var(--accent)' }}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Route breakdown */}
      <div className="panel-section">
        <div className="panel-section-title">Route Breakdown</div>
        <div className="route-bar-wrap">
          <div className="route-bar-label">
            <span>PostgreSQL</span>
            <span>{stats.dbCount} queries</span>
          </div>
          <div className="route-bar-track">
            <div className="route-bar-fill db" style={{ width: `${dbPct}%` }} />
          </div>
          <div className="route-bar-label">
            <span>Claude API</span>
            <span>{stats.llmCount} queries</span>
          </div>
          <div className="route-bar-track">
            <div className="route-bar-fill llm" style={{ width: `${llmPct}%` }} />
          </div>
          <div className="route-bar-label">
            <span>Cache HIT</span>
            <span>{stats.hits} queries</span>
          </div>
          <div className="route-bar-track">
            <div className="route-bar-fill hit" style={{ width: `${stats.hitRate}%` }} />
          </div>
        </div>
      </div>

      {/* Cache ring labels */}
      <div className="panel-section">
        <div className="panel-section-title">Cache Performance</div>
        <div className="cache-ring-labels">
          <div className="cache-ring-label">
            <span>Hit rate</span>
            <span>{stats.hitRate}%</span>
          </div>
          <div className="cache-ring-label">
            <span>Cache hits</span>
            <span>{stats.hits}</span>
          </div>
          <div className="cache-ring-label">
            <span>Cache misses</span>
            <span>{stats.total - stats.hits}</span>
          </div>
          <div className="cache-ring-label">
            <span>Est. latency saved</span>
            <span>{stats.hits > 0 ? `~${stats.hits * 450}ms` : '—'}</span>
          </div>
        </div>
      </div>
    </>
  );
}
