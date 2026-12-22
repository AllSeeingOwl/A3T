import React, { useState } from 'react';
import { LinkedText } from '../components/LinkedText';
import { RED_CARD_CATEGORIES } from '../utils/redCardData';
import { loadKey, siteAddress } from './api';
import { BigButton, CategoryBadge, ConnectionNotice, Countdown, ErrorText, inputClass, Page, TeamName, Waiting } from './shared';
import { HostAction, RoomView } from './types';
import { useRoom, useWakeLock } from './useRoom';

type Act = (action: HostAction, value?: number | string | null) => void;

const go = 'bg-emerald-500 text-arena-slate';
const stop = 'bg-red-400 text-arena-slate';
const plain = 'bg-slate-700 text-white';

const Lobby: React.FC<{ room: RoomView; act: Act }> = ({ room, act }) => {
  const ready = room.teams.filter((team) => team.players.length > 0).length >= 2;
  return (
    <>
      <p className="text-center">Game code<strong className="block text-6xl font-display tracking-[0.2em] text-arena-gold">{room.code}</strong></p>
      <p className="bg-arena-navy rounded-xl p-3">
        On the TV, open <strong className="break-all">{siteAddress()}</strong>, choose "Play with phones and a TV", then "This is the TV".
      </p>
      <BigButton disabled={!ready} onClick={() => act('start')} className={go}>Start game</BigButton>
      {!ready && <p className="text-slate-300">You can start once two teams have a player.</p>}
    </>
  );
};

const Question: React.FC<{ room: RoomView; act: Act; answerEndsAt: number | null }> = ({ room, act, answerEndsAt }) => {
  const { question, buzzed, phase } = room;
  if (!question) return null;
  return (
    <>
      <section className="bg-arena-navy rounded-xl p-4 flex flex-col gap-3">
        <p className="flex justify-between items-center">
          <span>Question {question.number} of {question.total}</span>
          <CategoryBadge category={question.category} className="text-sm" />
        </p>
        <p className="text-2xl leading-snug"><LinkedText text={question.text ?? ''} link={question.link ?? undefined} /></p>
        <p className="border-t border-slate-600 pt-3">
          <span className="text-slate-300">Answer: </span>
          <strong className="text-emerald-300 text-2xl">{room.answer}</strong>
          {!!room.variants?.length && <span className="block text-slate-300">Also accept: {room.variants.join(', ')}</span>}
        </p>
      </section>
      {phase === 'ready' && <BigButton onClick={() => act('show')} className={go}>Show question on TV</BigButton>}
      {phase === 'question' && <BigButton onClick={() => act('open')} className={go}>Open buzzers</BigButton>}
      {phase === 'open' && <p role="status" className="text-center text-2xl font-display uppercase text-emerald-300">Buzzers open</p>}
      {phase === 'buzzed' && buzzed && (
        <>
          <p role="status" className="text-center text-2xl">
            <strong>{buzzed.name}</strong>, <TeamName team={room.teams[buzzed.teamId]} />
            {answerEndsAt !== null && <span className="block text-4xl font-display"><Countdown key={answerEndsAt} endsAt={answerEndsAt} /></span>}
          </p>
          <div className="flex gap-3">
            <BigButton onClick={() => act('correct')} className={go}>Correct</BigButton>
            <BigButton onClick={() => act('wrong')} className={stop}>Wrong</BigButton>
          </div>
        </>
      )}
      {phase === 'revealed'
        ? <BigButton onClick={() => act('next')} className={go}>Next</BigButton>
        : phase !== 'ready' && <BigButton onClick={() => act('reveal')} className={plain}>Reveal answer, no points</BigButton>}
    </>
  );
};

const BossBattle: React.FC<{ room: RoomView; act: Act }> = ({ room, act }) => {
  const { list } = room;
  if (!list) return null;
  const playing = room.phase === 'list';
  return (
    <>
      <section className="bg-arena-navy rounded-xl p-4 flex flex-col gap-3">
        <h2 className="text-2xl font-display uppercase text-arena-gold">Boss Battle</h2>
        <p className="text-2xl leading-snug">{list.prompt}</p>
        {playing && <p>Asking <TeamName team={room.teams[list.teamId]} />. Tick each right answer: {list.found.length} of {list.required}.</p>}
        <ul className="flex flex-col gap-2">
          {list.items?.map((item, n) => (
            <li key={item}>
              <label className="flex items-center gap-3 min-h-11 text-lg">
                <input type="checkbox" className="w-6 h-6" disabled={!playing} checked={list.found.includes(item)} onChange={() => act('toggle_item', n)} />
                {item}
              </label>
            </li>
          ))}
        </ul>
      </section>
      {playing
        ? <BigButton onClick={() => act('list_failed')} className={stop}>Team failed</BigButton>
        : <BigButton onClick={() => act('next')} className={go}>Next</BigButton>}
    </>
  );
};

const Finish: React.FC<{ room: RoomView; act: Act }> = ({ room, act }) => {
  const [number, setNumber] = useState('');
  const tied = room.tiedTeamIds.map((id) => room.teams[id].name).join(' and ');
  if (room.phase === 'tie_guess') {
    return (
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (number.trim() && Number.isFinite(Number(number))) act('tie_answer', Number(number));
          setNumber('');
        }}
      >
        <h2 className="text-2xl font-display uppercase text-arena-gold">Tie-break</h2>
        {room.tie?.result && <p>Equally close! Ask another question.</p>}
        <p>Ask {tied} a question with a number for an answer. They type their guesses.</p>
        <p role="status">{room.tie?.guessedTeamIds.length ?? 0} of {room.tiedTeamIds.length} teams have guessed.</p>
        <label className="flex flex-col gap-2">
          The right answer
          <input inputMode="decimal" type="number" step="any" value={number} onChange={(e) => setNumber(e.target.value)} className={inputClass} />
        </label>
        <BigButton type="submit" disabled={!number.trim() || !room.tie?.guessedTeamIds.length} className={go}>Find the winner</BigButton>
      </form>
    );
  }
  return (
    <>
      <h2 className="text-3xl font-display uppercase text-arena-gold">
        {room.winnerTeamId !== null ? `${room.teams[room.winnerTeamId].name} win!` : "It's a tie!"}
      </h2>
      {room.tiedTeamIds.length > 1 && <BigButton onClick={() => act('tie_start')} className={go}>Start tie-break</BigButton>}
      <a href="?play" className="underline text-arena-gold text-lg">Set up another game</a>
    </>
  );
};

const RedCards: React.FC<{ room: RoomView; act: Act }> = ({ room, act }) => (
  <details className="bg-arena-navy rounded-xl p-3">
    <summary className="font-display uppercase text-xl text-red-300 min-h-11 flex items-center">Red Cards</summary>
    {RED_CARD_CATEGORIES.map((category) => (
      <section key={category.title} className="mt-3">
        <h3 className="font-bold">{category.title}</h3>
        <div className="flex flex-col gap-2 mt-2">
          {category.cards.map((card) => (
            <button key={card.type} type="button" aria-pressed={room.redCard === card.type} onClick={() => act('red_card', card.type)} className="text-left p-3 rounded-lg bg-slate-700">
              {card.title}
            </button>
          ))}
        </div>
      </section>
    ))}
  </details>
);

export const HostScreen: React.FC<{ code: string }> = ({ code }) => {
  const [key] = useState(() => loadKey('host', code));
  const { room, answerEndsAt, status, error, send } = useRoom(code, 'host', key);
  useWakeLock();

  if (status === 'refused') {
    return (
      <Page>
        <h1 className="text-3xl font-display uppercase mt-12">This phone isn't the host</h1>
        <p role="alert" className="text-lg">Only the phone that set up the game can run it.</p>
        <a href={`?join=${code}`} className="underline text-arena-gold text-lg">Join as a player</a>
      </Page>
    );
  }
  if (!room || status === 'not_found') return <Waiting status={status} />;

  const act: Act = (action, value) => send({ type: 'action', action, value });
  const { phase } = room;
  const playing = !['lobby', 'finished', 'tie_guess'].includes(phase);

  return (
    <Page>
      <ConnectionNotice status={status} />
      <h1 className="font-display uppercase tracking-wider text-slate-300">Host: {room.deckName}{phase !== 'lobby' && ` (${room.code})`}</h1>
      {room.redCard && (
        <BigButton onClick={() => act('red_card', null)} className="bg-red-400 text-arena-slate">Take down the Red Card</BigButton>
      )}
      <ErrorText>{error}</ErrorText>
      {phase === 'lobby' && <Lobby room={room} act={act} />}
      {room.question && <Question room={room} act={act} answerEndsAt={answerEndsAt} />}
      {room.list && <BossBattle room={room} act={act} />}
      {(phase === 'finished' || phase === 'tie_guess') && <Finish room={room} act={act} />}
      {room.canUndo && <BigButton onClick={() => act('undo')} className={plain}>Undo last ruling</BigButton>}
      <ul className="bg-arena-navy rounded-xl p-3 flex flex-col gap-2">
        {room.teams.map((team) => (
          <li key={team.id} className="flex justify-between gap-3">
            <span>
              <TeamName team={team} />{team.locked && ' (locked out)'}
              <span className="block text-sm text-slate-300">
                {team.players.map((p) => p.name + (p.connected ? '' : ' (offline)')).join(', ') || 'No players yet'}
              </span>
            </span>
            <strong className="text-2xl">{team.score}</strong>
          </li>
        ))}
      </ul>
      {playing && (
        <>
          <RedCards room={room} act={act} />
          <button
            type="button"
            onClick={() => { if (window.confirm('End the game now and show the final scores?')) act('end'); }}
            className="underline text-slate-300 min-h-11 mt-4"
          >
            End game
          </button>
        </>
      )}
    </Page>
  );
};
