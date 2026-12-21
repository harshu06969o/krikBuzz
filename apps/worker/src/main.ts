import { start } from '../../api/src/server.ts';
// Step 01 only exposes private health checks. Scheduled work starts in step 03.
start('worker');
