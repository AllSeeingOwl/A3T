import { describe, it, expect } from 'vitest';
import decksData from './defaultDecks.json';
import { Deck } from '../types/game';
import { splitLink } from '../utils/answerLink';

describe.each((decksData as Deck[]).map((d) => [d.deckName, d] as const))('%s', (_name, deck) => {
  const questions = deck.cards.flatMap((c) => c.questions);

  it('picks up every answer in the next question', () => {
    expect(questions[0].link).toBeUndefined();
    questions.slice(1).forEach((q, i) => {
      expect(q.link, q.questionText).toBeTruthy();
      expect(splitLink(q.questionText, q.link)[1], q.questionText).toBeTruthy();
      expect(splitLink(questions[i].answer, q.linkFrom ?? q.link)[1], q.questionText).toBeTruthy();
    });
  });

  it('has a source for every question and each category once per card', () => {
    questions.forEach((q) => expect(q.source, q.questionText).toMatch(/^https:\/\//));
    deck.cards.forEach((c) => {
      expect(new Set(c.questions.map((q) => q.category)).size).toBe(3);
      expect(c.questions.map((q) => q.step)).toEqual([0, 1, 2]);
    });
  });

  it('does not give an answer away in its own question', () => {
    questions.forEach((q) => expect(q.questionText.toLowerCase()).not.toContain(q.answer.toLowerCase()));
  });
});
