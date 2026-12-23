import React, { useEffect, useRef, useState } from 'react';
import { getRoom, JoinInfo, joinRoom, loadKey, saveKey } from './api';
import { BigButton, ConnectionNotice, ErrorText, inputClass, Page, TeamName, Waiting } from './shared';
import { teamColour } from './teamColour';
import { RoomView, Send } from './types';
import { useRoom, useWakeLock } from './useRoom';

const JoinForm: React.FC<{ code: string; onJoined: (key: string) => void }> = ({ code, onJoined }) => {
  const [info, setInfo] = useState<JoinInfo | null>(null);
  const [name, setName] = useState('');
  const [teamId, setTeamId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getRoom(code).then(setInfo).catch((e: Error) => setError(e.message));
  }, [code]);

  const join = async (e: React.FormEvent) => {
    e.preventDefault();
    if (teamId === null) return;
    setBusy(true);
    setError(null);
    try {
      const { playerKey } = await joinRoom(code, name, teamId);
      saveKey('player', code, playerKey);
      onJoined(playerKey);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <Page>
      <h1 className="text-3xl font-display uppercase tracking-wider text-arena-gold mt-4">Join game {code}</h1>
      <ErrorText>{error}</ErrorText>
      {!info && (error
        ? <a href="?play" className="underline text-arena-gold text-lg">Back to the start</a>
        : <p role="status">Finding the game...</p>)}
      {info && (
        <form onSubmit={join} className="flex flex-col gap-4">
          <label className="flex flex-col gap-2 text-lg">
            Your name
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={20} autoComplete="given-name" className={inputClass} />
          </label>
          <fieldset className="flex flex-col gap-2">
            <legend className="text-lg mb-2">Your team</legend>
            {info.teams.map((team) => (
              <label key={team.id} className="flex items-center gap-3 p-4 rounded-xl font-bold text-lg text-arena-slate" style={{ backgroundColor: teamColour(team.id) }}>
                <input type="radio" name="team" className="w-5 h-5" checked={teamId === team.id} onChange={() => setTeamId(team.id)} />
                {team.name}
              </label>
            ))}
          </fieldset>
          <BigButton type="submit" disabled={busy || !name.trim() || teamId === null} className="bg-emerald-500 text-arena-slate">
            {busy ? 'Joining...' : 'Join'}
          </BigButton>
        </form>
      )}
    </Page>
  );
};

const buzzerLabel = (room: RoomView): string => {
  const you = room.you!;
  if (room.phase === 'buzzed') {
    if (you.buzzed) return "You're first! Say your answer";
    return `${room.buzzed?.name} buzzed first`;
  }
  if (room.teams[you.teamId].locked && room.phase === 'open') return 'Locked out';
  if (room.phase === 'open') return 'Buzz!';
  if (room.phase === 'revealed') return room.answer ?? '';
  return 'Get ready';
};

const Buzzer: React.FC<{ room: RoomView; send: Send }> = ({ room, send }) => {
  const you = room.you!;
  const canBuzz = room.phase === 'open' && !room.teams[you.teamId].locked;
  const lit = canBuzz || you.buzzed;
  const buzz = () => { if (canBuzz) send({ type: 'buzz' }); };

  const wasLit = useRef(false);
  useEffect(() => {
    if (lit && !wasLit.current) navigator.vibrate?.(you.buzzed ? [80, 40, 80] : 60);
    wasLit.current = lit;
  }, [lit, you.buzzed]);

  return (
    <button
      type="button"
      // Pressing down is quicker than a full tap. Click covers keyboards and screen readers;
      // the server ignores the second buzz.
      onPointerDown={buzz}
      onClick={buzz}
      aria-disabled={!canBuzz}
      className={`flex-1 min-h-[55vh] w-full rounded-3xl p-6 font-display uppercase text-5xl break-words select-none touch-manipulation focus-visible:ring-4 focus-visible:ring-white focus:outline-none ${lit ? 'text-arena-slate active:scale-95' : 'bg-arena-navy text-slate-300 border-4 border-slate-600'}`}
      style={lit ? { backgroundColor: teamColour(you.teamId) } : undefined}
    >
      <span aria-live="assertive">{buzzerLabel(room)}</span>
    </button>
  );
};

const GuessForm: React.FC<{ guessed: boolean; send: Send }> = ({ guessed, send }) => {
  const [value, setValue] = useState('');
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (value.trim() && Number.isFinite(Number(value))) send({ type: 'guess', value: Number(value) });
        setValue('');
      }}
    >
      <label className="flex flex-col gap-2 text-2xl">
        Tie-break! Your team's guess
        <input inputMode="decimal" type="number" step="any" value={value} onChange={(e) => setValue(e.target.value)} className={`${inputClass} text-3xl`} />
      </label>
      <BigButton type="submit" disabled={!value.trim()} className="bg-emerald-500 text-arena-slate">{guessed ? 'Change guess' : 'Send guess'}</BigButton>
      {guessed && <p role="status" className="text-lg">Your team's guess is in.</p>}
    </form>
  );
};

const PlayerGame: React.FC<{ code: string; playerKey: string; onRefused: () => void }> = ({ code, playerKey, onRefused }) => {
  const { room, status, error, send } = useRoom(code, 'player', playerKey);
  useWakeLock();
  useEffect(() => {
    if (status === 'refused') onRefused();
  }, [status, onRefused]);

  if (!room?.you || status === 'not_found') return <Waiting status={status} />;
  const { phase, you } = room;
  const team = room.teams[you.teamId];

  return (
    <Page>
      <ConnectionNotice status={status} />
      <h1 className="flex justify-between text-xl">
        <span>{you.name}, <TeamName team={team} /></span>
        <span>{team.score} {team.score === 1 ? 'point' : 'points'}</span>
      </h1>
      <ErrorText>{error}</ErrorText>
      {phase === 'lobby' && (
        <>
          <p role="status" className="text-2xl">You're in! Waiting for the host to start.</p>
          <p>Wrong team? Switch before the game starts:</p>
          {room.teams.map((other) => (
            <BigButton key={other.id} disabled={other.id === team.id} onClick={() => send({ type: 'team', teamId: other.id })} style={{ backgroundColor: teamColour(other.id) }} className="text-arena-slate">
              {other.name}
            </BigButton>
          ))}
        </>
      )}
      {room.question && <Buzzer room={room} send={send} />}
      {room.list && (
        <div role="status" className="text-2xl flex flex-col gap-3">
          <h2 className="font-display uppercase text-arena-gold text-3xl">Boss Battle</h2>
          <p>{room.list.prompt}</p>
          {phase === 'list' && (room.list.teamId === team.id
            ? <p className="font-bold" style={{ color: teamColour(team.id) }}>Your team's turn! Say your answers.</p>
            : <p><TeamName team={room.teams[room.list.teamId]} /> are answering.</p>)}
        </div>
      )}
      {phase === 'tie_guess' && (room.tiedTeamIds.includes(team.id)
        ? <GuessForm guessed={!!room.tie?.guessedTeamIds.includes(team.id)} send={send} />
        : <p role="status" className="text-2xl">Tie-break! Watch the TV.</p>)}
      {phase === 'finished' && (
        <p role="status" className="text-4xl font-display uppercase text-arena-gold">
          {room.winnerTeamId === null ? "It's a tie!" : room.winnerTeamId === team.id ? 'Your team won!' : `${room.teams[room.winnerTeamId].name} win!`}
        </p>
      )}
    </Page>
  );
};

export const PlayerScreen: React.FC<{ code: string }> = ({ code }) => {
  const [key, setKey] = useState(() => loadKey('player', code));
  const [forget] = useState(() => () => {
    saveKey('player', code, null);
    setKey(null);
  });
  return key
    ? <PlayerGame code={code} playerKey={key} onRefused={forget} />
    : <JoinForm code={code} onJoined={setKey} />;
};
