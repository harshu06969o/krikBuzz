export const healthy = { status: 'ok' } as const;
export type Readiness = { status: 'ready'; postgres: true; redis: true; simulatorAgeMs: null };
export function isReady(value: unknown): value is Readiness {
  return (
    typeof value === 'object' &&
    value !== null &&
    'status' in value &&
    value.status === 'ready' &&
    'postgres' in value &&
    value.postgres === true &&
    'redis' in value &&
    value.redis === true &&
    'simulatorAgeMs' in value &&
    value.simulatorAgeMs === null
  );
}
