import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, cleanup } from '@testing-library/react';
import * as Board from './ArenaBoard';
import { useGameStore } from '../hooks/useGameStore';
import { Deck } from '../types/game';

const ArenaBoard = Board.ArenaBoard;
const q = (step: number, questionText: string, answer: string, extra = {}) =>
  ({ step, category: 'Animation', questionText, answer, acceptedVariants: [], points: 1, ...extra });
const list = { enabled: false, listCategory: 'Animation', promptText: '', correctItems: [], requiredToPass: 0, points: 0 };
const makeDeck = (firstLink = {}) => ({
  deckId: 't', deckName: 'T', deckDescription: '',
  cards: [
    { cardId: '1', parentTheme: '', bridgeLinkExplanation: '', questions: [
      q(0, 'Bird of peace?', 'A dove', firstLink),
      q(1, 'Dover cliffs colour?', 'Forest green', { link: 'dove' }),
      q(2, 'Who played Forrest Gump?', 'Tom Hanks', { link: 'Forrest', linkFrom: 'Forest' }),
    ], listQuestion: { ...list, enabled: true, promptText: 'Name the ghosts', points: 3 } },
    { cardId: '2', parentTheme: '', bridgeLinkExplanation: '', questions: [
      q(0, 'Hank Hill sells what?', 'Propane', { link: 'Hank' }), q(1, 'Old style?', 'Yes'), q(2, 'Last?', 'No'),
    ], listQuestion: list },
  ],
}) as unknown as Deck;
const lit = () => Array.from(document.querySelectorAll('mark')).map((m) => m.textContent);
const press = (name: RegExp) => fireEvent.click(screen.getByRole('button', { name }));

describe('ArenaBoard answer links', () => {
  beforeEach(() => useGameStore.getState().startMatch(makeDeck(), 'A', 'B'));
  afterEach(cleanup);

  it('shows the last answer only once its question is over, with the link lit in both', () => {
    render(<ArenaBoard />);
    expect(screen.queryByText(/last answer/i)).toBeNull();
    expect(lit()).toEqual([]);
    press(/^Correct/);
    expect(screen.getByText(/last answer/i)).toBeTruthy();
    expect(lit()).toEqual(['dove', 'Dove']);
    press(/^Correct/);
    expect(lit()).toEqual(['Forest', 'Forrest']);
  });

  it('carries the link past a Boss Battle, and plays unlinked questions with nothing lit', () => {
    render(<ArenaBoard />);
    press(/^Correct/); press(/^Correct/); press(/^Correct/);
    expect(screen.getByText('Name the ghosts')).toBeTruthy();
    press(/List Failed/);
    expect(lit()).toEqual(['Hank', 'Hank']);
    press(/^Correct/);
    expect(screen.getByText('Propane')).toBeTruthy();
    expect(lit()).toEqual([]);
  });

  it('still plays the Boss Battle when both teams miss the third question', () => {
    render(<ArenaBoard />);
    press(/^Correct/); press(/^Correct/);
    press(/Missed/); press(/Steal Failed/);
    expect(screen.queryByText('Name the ghosts')).toBeNull();
    press(/Boss Battle/);
    expect(screen.getByText('Name the ghosts')).toBeTruthy();
    press(/List Failed/);
    // The second card has no Boss Battle, so a miss there goes straight on.
    press(/^Correct/); press(/^Correct/);
    press(/Missed/); press(/Steal Failed/); press(/Next Chain/);
    expect(useGameStore.getState().currentScreen).toBe('SUMMARY');
  });

  it('lights nothing when a scanned card starts mid-chain', () => {
    useGameStore.getState().startMatch(makeDeck({ link: 'Bird' }), 'A', 'B');
    render(<ArenaBoard />);
    expect(lit()).toEqual([]);
  });
});
