import { describe, it, expect } from 'vitest';
import { splitLink, previousQuestion } from './answerLink';
import { Deck } from '../types/game';

describe('splitLink', () => {
  it('splits around the link whatever its case, keeping the text as written', () => {
    expect(splitLink('Dover is famous', 'dove')).toEqual(['', 'Dove', 'r is famous']);
  });
  it('returns the whole text when there is no link or it is not in the text', () => {
    expect(splitLink('A dove')).toEqual(['A dove', '', '']);
    expect(splitLink('A dove', 'hawk')).toEqual(['A dove', '', '']);
  });
});

describe('previousQuestion', () => {
  const card = (n: number) => ({ questions: [0, 1, 2].map((s) => ({ answer: `${n}${s}` })) });
  const deck = { cards: [card(0), card(1)] } as unknown as Deck;
  it('is the question before, across cards, and nothing at the start', () => {
    expect(previousQuestion(deck, 0, 0)).toBeNull();
    expect(previousQuestion(deck, 0, 2)?.answer).toBe('01');
    expect(previousQuestion(deck, 1, 0)?.answer).toBe('02');
    expect(previousQuestion(null, 0, 1)).toBeNull();
  });
});
