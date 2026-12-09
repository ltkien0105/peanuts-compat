/** Result words as tools/harvest.py writes them: Runs, Runs slow, Fails: <what>, Unclear, No log. */
export type ResultClass = 'runs' | 'slow' | 'fails' | 'unclear' | 'nolog';

export function classOf(result: string): ResultClass {
  if (result.startsWith('Runs slow')) return 'slow';
  if (result.startsWith('Runs')) return 'runs';
  if (result.startsWith('Fails')) return 'fails';
  if (result.startsWith('Unclear')) return 'unclear';
  return 'nolog';
}

/** What follows "Fails: ", in the digest's words. */
export function reasonOf(result: string): string {
  return result.startsWith('Fails: ') ? result.slice(7) : '';
}
