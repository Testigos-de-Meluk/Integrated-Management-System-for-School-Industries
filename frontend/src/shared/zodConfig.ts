/**
 * Zod checks if it can use eval() to run faster, and the Content-Security-Policy blocks it: every
 * page reported a violation that could hide a real attack. Without that check it works the same.
 *
 * It must be the FIRST import of main.tsx: Zod decides it when the first schema is created.
 */
import { z } from "zod";

z.config({ jitless: true });
