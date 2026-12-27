export type Category = 'Animation' | 'Video Games' | 'Pro Wrestling';
export type ScreenState = 'LOBBY' | 'ARENA' | 'SUMMARY' | 'TIEBREAKER';
export type QuestionStep = 0 | 1 | 2; // 0 = Quest 1, 1 = Quest 2, 2 = Quest 3

export interface Question {
  step: QuestionStep;
  category: Category;
  questionText: string;
  answer: string;
  acceptedVariants: string[];
  points: number;
  link?: string; // the word in this question that picks up the last answer
  linkFrom?: string; // that word in the last answer, if it only sounds like the link
  sources?: string[]; // the two sites the answer was checked on; the second is never Wikipedia
  sheetId?: string; // its ID in the question sheet, if the deck was made from a chain
  pairId?: string; // the ID of the same fact asked the other way round
}

export interface ListQuestion {
  enabled: boolean;
  listCategory: Category;
  promptText: string;
  correctItems: string[];
  requiredToPass: number;
  points: number;
  sources?: string[];
  sheetId?: string;
  pairId?: string;
}

export interface ChainCard {
  cardId: string;
  parentTheme: string;
  bridgeLinkExplanation: string;
  questions: [Question, Question, Question];
  listQuestion: ListQuestion;
}

export interface Deck {
  _comment?: string;
  deckId: string;
  deckName: string;
  deckDescription: string;
  cards: ChainCard[];
}

export interface Team {
  name: string;
  score: number;
}

export interface GameState {
  currentScreen: ScreenState;
  teams: {
    teamA: Team;
    teamB: Team;
  };
  activeTeam: 'teamA' | 'teamB';
  selectedDeck: Deck | null;
  currentCardIndex: number;
  currentStepIndex: QuestionStep;
  questionStage: 'HIDDEN' | 'REVEALED_QUESTION' | 'REVEALED_ANSWER' | 'STEAL_WINDOW' | 'LIST_ACTIVE' | 'LIST_REVEALED';
  timerSeconds: number;
  timerActive: boolean;
  activeRedCard: 'CATEGORY_VIOLATIONS' | 'MEDIUM_VIOLATIONS' | 'CANON_VIOLATIONS' | 'GAMEPLAY_VIOLATIONS' | 'REFEREE_TOOLS' | null;
  easyModeTeam: 'teamA' | 'teamB' | null;
}

export interface RedCardCategory {
  title: string;
  cards: RedCard[];
}

export interface RedCard {
  type: string;
  suggestedPenalties?: string[];
  title: string;
  description: string;
  examples: string[];
  _normalizedTitle?: string;
  _normalizedDescription?: string;
  _normalizedExamplesStr?: string;
}
