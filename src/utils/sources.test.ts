import { describe, it, expect } from 'vitest';
import { sourceProblem } from './sources';

const wiki = 'https://en.wikipedia.org/wiki/Paris';

describe('sourceProblem', () => {
  it('accepts Wikipedia backed up by another site', () => {
    expect(sourceProblem([wiki, 'https://www.britannica.com/place/Paris'])).toBeNull();
  });
  it('accepts extra links, as long as one of them is another site', () => {
    expect(sourceProblem([wiki, `${wiki}_2`, 'https://www.wwe.com/a', 'https://aew.com/b'])).toBeNull();
  });
  it.each([
    [[wiki, `${wiki}_2`, `${wiki}_3`], 'Wikipedia'],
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
