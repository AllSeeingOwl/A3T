const SERVER = import.meta.env.VITE_API_URL.replace(/\/$/, '');

export type PhoneScreen = { name: 'play' } | { name: 'host' | 'tv' | 'join'; code: string };

// Which screen an address asks for: ?play, ?host=CODE, ?tv=CODE or ?join=CODE.
export const screenFromAddress = (search: string): PhoneScreen | null => {
  const params = new URLSearchParams(search);
  for (const name of ['host', 'tv', 'join'] as const) {
    const code = params.get(name);
    if (code) return { name, code: code.trim().toUpperCase() };
  }
  return params.has('play') ? { name: 'play' } : null;
};

export const joinAddress = (code: string) =>
  `${window.location.origin}${window.location.pathname}?join=${encodeURIComponent(code)}`;

export const siteAddress = () =>
  `${window.location.host}${window.location.pathname}`.replace(/\/$/, '');

export const socketAddress = (code: string) =>
  `${SERVER.replace(/^http/, 'ws')}/ws/rooms/${encodeURIComponent(code)}`;

const request = async <T>(path: string, body?: unknown): Promise<T> => {
  let response: Response;
  try {
    response = await fetch(`${SERVER}/api/rooms${path}`, body === undefined ? undefined : {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("Couldn't reach the game server. Check your connection and try again.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof data?.detail === 'string' ? data.detail : 'Something went wrong. Try again.');
  }
  return data as T;
};

export interface DeckSummary {
  id: string;
  name: string;
  description: string;
  questions: number;
}

export interface JoinInfo {
  code: string;
  teams: { id: number; name: string }[];
}

export const listDecks = () => request<DeckSummary[]>('/decks');
export const createRoom = (deckId: string, teams: string[]) =>
  request<{ code: string; hostKey: string }>('', { deck_id: deckId, teams });
export const getRoom = (code: string) => request<JoinInfo>(`/${encodeURIComponent(code)}`);
export const joinRoom = (code: string, name: string, teamId: number) =>
  request<{ playerKey: string }>(`/${encodeURIComponent(code)}/players`, { name, team_id: teamId });

export const wakeServer = async (): Promise<boolean> => {
  try {
    return (await fetch(`${SERVER}/health`)).ok;
  } catch {
    return false;
  }
};

// Keys let a phone come back to the same game. Private browsing can refuse storage, in which
// case they last until the page is closed.
const memory = new Map<string, string>();

export const loadKey = (role: 'host' | 'player', code: string): string | null => {
  const name = `a3t-${role}-${code}`;
  try {
    return localStorage.getItem(name) ?? memory.get(name) ?? null;
  } catch {
    return memory.get(name) ?? null;
  }
};

export const saveKey = (role: 'host' | 'player', code: string, key: string | null) => {
  const name = `a3t-${role}-${code}`;
  if (key) memory.set(name, key);
  else memory.delete(name);
  try {
    if (key) localStorage.setItem(name, key);
    else localStorage.removeItem(name);
  } catch {
    // Kept in memory above.
  }
};
