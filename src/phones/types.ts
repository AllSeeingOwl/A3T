import { Category } from '../types/game';

// What the server sends each screen: see Room.view() in src/rooms/game.py.
export type Phase =
  | 'lobby' | 'ready' | 'question' | 'open' | 'buzzed' | 'revealed'
  | 'list' | 'list_revealed' | 'tie_guess' | 'finished';

export interface RoomTeam {
  id: number;
  name: string;
  score: number;
  locked: boolean;
  players: { name: string; connected: boolean }[];
}

export interface RoomView {
  code: string;
  role: 'host' | 'tv' | 'player';
  phase: Phase;
  deckName: string;
  teams: RoomTeam[];
  question: {
    number: number;
    total: number;
    category: Category;
    points: number;
    text: string | null;
    link: string | null;
  } | null;
  lastAnswer: { text: string; link: string | null } | null;
  answer: string | null; // only the host gets this before it's revealed
  variants?: string[]; // host only
  buzzed: { name: string; teamId: number } | null;
  answerMsLeft: number | null;
  list: {
    category: Category;
    prompt: string;
    required: number;
    points: number;
    teamId: number;
    found: string[];
    items: string[] | null; // only the host gets this before it's revealed
  } | null;
  redCard: string | null;
  tiedTeamIds: number[];
  winnerTeamId: number | null;
  tie: {
    guessedTeamIds: number[];
    result: { answer: number; guesses: { teamId: number; guess: number }[] } | null;
  } | null;
  canUndo?: boolean; // host only
  you?: { name: string; teamId: number; buzzed: boolean }; // player only
}

export type HostAction =
  | 'start' | 'show' | 'open' | 'correct' | 'wrong' | 'reveal' | 'next' | 'toggle_item'
  | 'list_failed' | 'undo' | 'red_card' | 'end' | 'tie_start' | 'tie_answer';

export type ScreenMessage =
  | { type: 'action'; action: HostAction; value?: number | string | null }
  | { type: 'buzz' }
  | { type: 'guess'; value: number }
  | { type: 'team'; teamId: number };

export type Send = (message: ScreenMessage) => void;
