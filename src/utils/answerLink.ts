import { Deck, Question, QuestionStep } from '../types/game';

// [before, link, after], so the link can be lit up. Without a link, or if it isn't in the
// text, everything is in the first part.
export const splitLink = (text: string, link?: string): [string, string, string] => {
  const at = link ? text.toLowerCase().indexOf(link.toLowerCase()) : -1;
  if (!link || at < 0) return [text, '', ''];
  return [text.slice(0, at), text.slice(at, at + link.length), text.slice(at + link.length)];
};

// The question whose answer this one picks up. The chain runs through the whole deck, so a
// card's first question follows the last one of the card before (list questions are skipped).
export const previousQuestion = (deck: Deck | null, cardIndex: number, step: QuestionStep): Question | null => {
  if (step > 0) return deck?.cards[cardIndex]?.questions[step - 1] ?? null;
  return deck?.cards[cardIndex - 1]?.questions[2] ?? null;
};
