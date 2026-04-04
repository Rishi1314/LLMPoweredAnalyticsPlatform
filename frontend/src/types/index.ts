export interface QueryResponse {
  query: string;
  route: 'db' | 'llm';
  classification: 'simple' | 'complex';
  confidence: number;
  answer: string;
  cache_hit: boolean;
}

export interface HealthResponse {
  status: 'ok' | 'degraded';
  postgres: boolean;
  redis: boolean;
  classifier: boolean;
  cache_stats: {
    keyspace_hits?: number;
    keyspace_misses?: number;
    connected_clients?: number;
    error?: string;
  };
}

export interface QueryRecord {
  id: number;
  query: string;
  response: QueryResponse;
  responseTimeMs: number;
  timestamp: Date;
}
