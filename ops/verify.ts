import { spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';

const project = 'krikbuzz-check-' + randomUUID();
function compose(...args: string[]) {
  const result = spawnSync('docker', ['compose', '-p', project, '-f', 'ops/checks.yaml', ...args], {
    stdio: 'inherit',
  });
  if (result.error)
    throw new Error(
      'Docker Compose unavailable. Use Docker Desktop or see README for native WSL verification.',
    );
  return result.status ?? 1;
}
try {
  process.exitCode = compose('up', '--build', '--exit-code-from', 'checks', 'checks');
} finally {
  // Only this invocation's random, disposable Compose project owns these volumes.
  if (compose('down', '--volumes', '--remove-orphans') !== 0) process.exitCode = 1;
}
