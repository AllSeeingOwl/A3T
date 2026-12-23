import React, { useEffect, useState } from 'react';
import { createRoom, DeckSummary, listDecks, saveKey, wakeServer } from './api';
import { BigButton, ErrorText, inputClass, Page } from './shared';

const MAX_TEAMS = 6;
type Choice = 'host' | 'tv' | 'join';

const CodeForm: React.FC<{ screen: 'tv' | 'join' }> = ({ screen }) => {
  const [code, setCode] = useState('');
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (code.trim()) window.location.search = `?${screen}=${encodeURIComponent(code.trim().toUpperCase())}`;
      }}
    >
      <label className="flex flex-col gap-2 text-lg">
        Game code
        <input
          autoFocus
          value={code}
          onChange={(e) => setCode(e.target.value)}
          maxLength={4}
          autoComplete="off"
          autoCapitalize="characters"
          spellCheck={false}
          className={`${inputClass} text-center text-4xl uppercase tracking-[0.3em]`}
        />
      </label>
      <p className="text-slate-300">It's on the host's phone{screen === 'join' && ' and the TV'}.</p>
      <BigButton type="submit" disabled={!code.trim()} className="bg-arena-gold text-arena-slate">
        {screen === 'tv' ? 'Show the game here' : 'Join'}
      </BigButton>
    </form>
  );
};

const HostForm: React.FC = () => {
  const [decks, setDecks] = useState<DeckSummary[]>([]);
  const [deckId, setDeckId] = useState('');
  const [teams, setTeams] = useState(['Team A', 'Team B']);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    listDecks()
      .then((found) => {
        setDecks(found);
        setDeckId(found[0]?.id ?? '');
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { code, hostKey } = await createRoom(deckId, teams);
      saveKey('host', code, hostKey);
      window.location.search = `?host=${code}`;
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <form onSubmit={create} className="flex flex-col gap-4">
      <fieldset className="flex flex-col gap-2">
        <legend className="text-lg mb-2">Deck</legend>
        {decks.length === 0 && !error && <p role="status">Loading decks...</p>}
        {decks.map((deck) => (
          <label key={deck.id} className={`flex gap-3 p-3 rounded-xl border-2 bg-arena-navy ${deck.id === deckId ? 'border-arena-gold' : 'border-slate-600'}`}>
            <input type="radio" name="deck" checked={deck.id === deckId} onChange={() => setDeckId(deck.id)} />
            <span>
              <span className="font-bold block">{deck.name} ({deck.questions} questions)</span>
              <span className="text-sm text-slate-300">{deck.description}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <fieldset className="flex flex-col gap-2">
        <legend className="text-lg mb-2">Teams</legend>
        {teams.map((team, n) => (
          <div key={n} className="flex gap-2">
            <input
              aria-label={`Team ${n + 1} name`}
              value={team}
              maxLength={20}
              onChange={(e) => setTeams(teams.map((old, i) => (i === n ? e.target.value : old)))}
              className={inputClass}
            />
            {teams.length > 2 && (
              <button type="button" aria-label={`Remove team ${n + 1}`} onClick={() => setTeams(teams.filter((_, i) => i !== n))} className="px-4 rounded-xl bg-slate-700">
                ✕
              </button>
            )}
          </div>
        ))}
        {teams.length < MAX_TEAMS && (
          <BigButton
            onClick={() => {
              const letter = [...'ABCDEF'].find((l) => !teams.includes(`Team ${l}`));
              setTeams([...teams, `Team ${letter ?? teams.length + 1}`]);
            }}
            className="bg-slate-700"
          >
            Add a team
          </BigButton>
        )}
      </fieldset>
      <ErrorText>{error}</ErrorText>
      <BigButton type="submit" disabled={busy || !deckId} className="bg-emerald-500 text-arena-slate">
        {busy ? 'Setting up...' : 'Create game'}
      </BigButton>
    </form>
  );
};

export const StartScreen: React.FC = () => {
  const [awake, setAwake] = useState(false);
  const [choice, setChoice] = useState<Choice | null>(null);

  useEffect(() => {
    let stopped = false;
    const wake = async () => {
      while (!stopped && !(await wakeServer())) await new Promise((r) => setTimeout(r, 3000));
      if (!stopped) setAwake(true);
    };
    void wake();
    return () => { stopped = true; };
  }, []);

  return (
    <Page>
      <h1 className="text-3xl font-display uppercase tracking-wider text-arena-gold mt-4">Play with phones and a TV</h1>
      {!awake && (
        <p role="status" className="bg-arena-navy border border-arena-amber rounded-xl p-3">
          Waking the game server. This can take up to two minutes the first time.
        </p>
      )}
      {choice === null && (
        <>
          <BigButton onClick={() => setChoice('host')} className="bg-arena-gold text-arena-slate">Host a game</BigButton>
          <BigButton onClick={() => setChoice('tv')} className="bg-blue-400 text-arena-slate">This is the TV</BigButton>
          <BigButton onClick={() => setChoice('join')} className="bg-pink-400 text-arena-slate">Join a game</BigButton>
          <ol className="list-decimal pl-6 text-slate-300 flex flex-col gap-1">
            <li>The host sets up a game on their phone and gets a code.</li>
            <li>Open this page on the TV, choose "This is the TV" and enter the code.</li>
            <li>Everyone else scans the QR code on the TV.</li>
          </ol>
          <a href={window.location.pathname} className="underline text-slate-300">Play on one screen instead</a>
        </>
      )}
      {choice !== null && (
        <>
          {awake && (choice === 'host' ? <HostForm /> : <CodeForm screen={choice} />)}
          <BigButton onClick={() => setChoice(null)} className="bg-slate-700">Back</BigButton>
        </>
      )}
    </Page>
  );
};
