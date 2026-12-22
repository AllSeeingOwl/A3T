import { describe, it, expect } from 'vitest';
import { sourceProblem } from './sources';

const wiki = 'https://en.wikipedia.org/wiki/Paris';

describe('sourceProblem', () => {
  it('accepts Wikipedia backed up by another site', () => {
    expect(sourceProblem([wiki, 'https://www.britannica.com/place/Paris'])).toBeNull();
  });
  it.each([
    [undefined, 'two'],
    [[wiki], 'two'],
    [[wiki, 'Britannica'], 'full web links'],
    [[wiki, 'https://simple.wikipedia.org/wiki/Paris'], 'Wikipedia'],
    [[wiki, 'https://www.wikiwand.com/en/Paris'], 'Wikipedia'],
    [['https://www.wwe.com/a', 'https://wwe.com/b'], 'same site'],
  ])('rejects %j', (sources, problem) => {
    expect(sourceProblem(sources)).toContain(problem);
  });
});
