import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { loadKey, saveKey, screenFromAddress } from './api';
import { HostScreen } from './HostScreen';
import { PlayerScreen } from './PlayerScreen';
import { TvScreen } from './TvScreen';
import { Phase, RoomView } from './types';

class FakeSocket {
  static OPEN = 1;
  static all: FakeSocket[] = [];
  readyState = 1;
  sent: { type: string }[] = [];
  onopen?: () => void;
  onmessage?: (event: { data: string }) => void;
  onclose?: (event: { code: number }) => void;
  constructor() { FakeSocket.all.push(this); }
  send(text: string) { this.sent.push(JSON.parse(text)); }
  close() { this.readyState = 3; }
}
const socket = () => FakeSocket.all[FakeSocket.all.length - 1];
const show = (room: RoomView) =>
  act(() => socket().onmessage?.({ data: JSON.stringify({ type: 'room', room }) }));

const roomIn = (phase: Phase, extra: Partial<RoomView> = {}): RoomView => ({
  code: 'BCDF', role: 'tv', phase, deckName: 'Test deck',
  teams: [
    { id: 0, name: 'Reds', score: 2, locked: false, players: [{ name: 'Al', connected: true }] },
    { id: 1, name: 'Blues', score: 0, locked: false, players: [{ name: 'Bo', connected: true }] },
  ],
  question: {
    number: 2, total: 3, category: 'Video Games', points: 1,
    text: phase === 'ready' ? null : 'Which King fights in Tekken?', link: phase === 'ready' ? null : 'King',
  },
  lastAnswer: { text: 'The Lion King', link: 'King' },
  answer: null, buzzed: null, answerMsLeft: null, list: null, redCard: null,
  tiedTeamIds: [], winnerTeamId: null, tie: null, ...extra,
});
const you = { name: 'Al', teamId: 0, buzzed: false };

beforeEach(() => {
  FakeSocket.all = [];
  vi.stubGlobal('WebSocket', FakeSocket);
  vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new Error('offline'))));
  localStorage.clear();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('addresses', () => {
  it('pick the screen', () => {
    expect(screenFromAddress('?play')).toEqual({ name: 'play' });
    expect(screenFromAddress('?tv=bcdf')).toEqual({ name: 'tv', code: 'BCDF' });
    expect(screenFromAddress('?join= BCDF ')).toEqual({ name: 'join', code: 'BCDF' });
    expect(screenFromAddress('')).toBeNull();
    expect(screenFromAddress('?scan=uk-chain-001')).toBeNull();
  });
});

describe('player', () => {
  beforeEach(() => saveKey('player', 'BCDF', 'al-key'));

  it('buzzes only while the buzzers are open', () => {
    render(<PlayerScreen code="BCDF" />);
    act(() => socket().onopen?.());
    expect(socket().sent).toEqual([{ type: 'hello', role: 'player', key: 'al-key' }]);
    socket().sent = [];

    show(roomIn('question', { you }));
    fireEvent.pointerDown(screen.getByRole('button', { name: 'Get ready' }));
    expect(socket().sent).toEqual([]);

    show(roomIn('open', { you }));
    fireEvent.pointerDown(screen.getByRole('button', { name: 'Buzz!' }));
    expect(socket().sent).toEqual([{ type: 'buzz' }]);

    show(roomIn('buzzed', { you: { ...you, buzzed: true }, buzzed: { name: 'Al', teamId: 0 } }));
    expect(screen.getByRole('button', { name: /You're first/ })).toHaveAttribute('aria-disabled', 'true');
    show(roomIn('buzzed', { you, buzzed: { name: 'Bo', teamId: 1 } }));
    expect(screen.getByRole('button', { name: 'Bo buzzed first' })).toBeInTheDocument();
  });

  it('is locked out after a miss', () => {
    render(<PlayerScreen code="BCDF" />);
    const room = roomIn('open', { you });
    room.teams[0].locked = true;
    show(room);
    expect(screen.getByRole('button', { name: 'Locked out' })).toHaveAttribute('aria-disabled', 'true');
  });

  it('is told when the game has gone, even part-way through', () => {
    render(<PlayerScreen code="BCDF" />);
    show(roomIn('open', { you }));
    act(() => socket().onclose?.({ code: 4404 }));
    expect(screen.getByRole('alert')).toHaveTextContent('the game has ended');
  });

  it('believes a message saying the game has gone, and stops trying', () => {
    vi.useFakeTimers();
    render(<PlayerScreen code="BCDF" />);
    act(() => socket().onmessage?.({ data: JSON.stringify({ type: 'closed', reason: 'not_found' }) }));
    expect(screen.getByRole('alert')).toHaveTextContent('the game has ended');
    act(() => socket().onclose?.({ code: 1006 }));
    act(() => { vi.advanceTimersByTime(60_000); });
    expect(FakeSocket.all).toHaveLength(1);
    expect(screen.getByRole('alert')).toBeInTheDocument();
  });

  it('goes back to the join form if its key is refused', () => {
    render(<PlayerScreen code="BCDF" />);
    act(() => socket().onclose?.({ code: 4403 }));
    expect(screen.getByRole('heading', { name: 'Join game BCDF' })).toBeInTheDocument();
    expect(loadKey('player', 'BCDF')).toBeNull();
  });

  it('reconnects after losing signal', () => {
    vi.useFakeTimers();
    render(<PlayerScreen code="BCDF" />);
    show(roomIn('open', { you }));
    act(() => socket().onclose?.({ code: 1006 }));
    expect(screen.getByText('Reconnecting...')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1000); });
    expect(FakeSocket.all).toHaveLength(2);
    show(roomIn('open', { you }));
    expect(screen.queryByText('Reconnecting...')).not.toBeInTheDocument();
  });

  it('replaces a connection that stops answering', () => {
    vi.useFakeTimers();
    render(<PlayerScreen code="BCDF" />);
    show(roomIn('open', { you }));
    act(() => { vi.advanceTimersByTime(28_500); });
    expect(FakeSocket.all).toHaveLength(2);
  });
});

describe('host', () => {
  it('sees the answer and rules on it', () => {
    saveKey('host', 'BCDF', 'host-key');
    render(<HostScreen code="BCDF" />);
    show(roomIn('buzzed', { role: 'host', answer: 'A jaguar', variants: ['Jaguar'], buzzed: { name: 'Al', teamId: 0 } }));
    expect(screen.getByText('A jaguar')).toBeInTheDocument();
    socket().sent = [];
    fireEvent.click(screen.getByRole('button', { name: 'Correct' }));
    expect(socket().sent).toEqual([{ type: 'action', action: 'correct' }]);
  });

  it('is refused without the key', () => {
    render(<HostScreen code="BCDF" />);
    act(() => socket().onclose?.({ code: 4403 }));
    expect(screen.getByRole('heading', { name: "This phone isn't the host" })).toBeInTheDocument();
  });
});

describe('TV', () => {
  it('lights up the link and shows the answer once revealed', () => {
    render(<TvScreen code="BCDF" />);
    show(roomIn('ready'));
    expect(screen.queryByText(/Tekken/)).not.toBeInTheDocument();
    show(roomIn('question'));
    expect(screen.getAllByText('King').map((e) => e.tagName)).toEqual(['MARK', 'MARK']);
    show(roomIn('revealed', { answer: 'A jaguar', buzzed: { name: 'Al', teamId: 0 } }));
    expect(screen.getByText('A jaguar')).toBeInTheDocument();
  });

  it('shows a Red Card, and ignores one it does not know', () => {
    render(<TvScreen code="BCDF" />);
    show(roomIn('question', { redCard: 'KAYFABE' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Kayfabe');
    show(roomIn('question', { redCard: 'NEW_CARD' }));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});
