// Must be the first import in main.tsx: zod decides when each schema is built whether to
// compile a fast path with `new Function`, and probing for that is a CSP violation
// (nginx sends no 'unsafe-eval'), which Chrome logs as a console error.
import { z } from 'zod';

z.config({ jitless: true });
