import { describe, it, expect } from 'vitest';
import decksData from './defaultDecks.json';
import { Deck } from '../types/game';
import { sourceProblem } from '../utils/sources';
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

  it('has two sources for every question, the second not Wikipedia', () => {
    const lists = deck.cards.map((c) => c.listQuestion).filter((l) => l.enabled);
    [...questions, ...lists].forEach((q) => {
      const text = 'questionText' in q ? q.questionText : q.promptText;
      expect(sourceProblem(q.sources), text).toBeNull();
    });
  });

  it('has each category once per card', () => {
    deck.cards.forEach((c) => {
      expect(new Set(c.questions.map((q) => q.category)).size).toBe(3);
      expect(c.questions.map((q) => q.step)).toEqual([0, 1, 2]);
    });
  });

  it('does not give an answer away in its own question', () => {
    questions.forEach((q) => expect(q.questionText.toLowerCase()).not.toContain(q.answer.toLowerCase()));
  });

  it('never has both halves of a pair or the same question twice', () => {
    const used = [...questions, ...deck.cards.map((c) => c.listQuestion)].filter((q) => q.sheetId);
    const ids = used.map((q) => q.sheetId);
    expect(new Set(ids).size).toBe(ids.length);
    used.forEach((q) => expect(ids, q.sheetId).not.toContain(q.pairId));
  });
});
