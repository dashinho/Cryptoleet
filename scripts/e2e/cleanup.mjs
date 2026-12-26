// Removes the test accounts race.mjs created from the local Docker database, with the races
// only they played. The rules for what counts as a test account are in cleanup.sql.
//
//   npm run cleanup     (from scripts/e2e, while `docker compose up` is running)
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const sql = readFileSync(path.join(here, 'cleanup.sql'), 'utf8');

// psql runs inside the db container, which already knows the database user and name.
// -q hides command tags, -A -t print bare rows: the output is the deleted usernames.
const output = execFileSync(
  'docker',
  ['compose', 'exec', '-T', 'db', 'sh', '-c', 'psql -q -A -t -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'],
  { cwd: path.join(here, '../..'), input: sql, encoding: 'utf8' },
);
const deleted = output.split('\n').filter(Boolean);
console.log(deleted.length === 0 ? 'No test accounts to delete.' : `Deleted ${deleted.length} test account(s): ${deleted.join(', ')}`);
