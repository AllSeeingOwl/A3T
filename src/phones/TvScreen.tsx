import React from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { LinkedText } from '../components/LinkedText';
import { RED_CARD_CATEGORIES } from '../utils/redCardData';
import { joinAddress, siteAddress } from './api';
import { CategoryBadge, ConnectionNotice, Countdown, TeamName, Waiting } from './shared';
import { teamColour } from './teamColour';
import { RoomView } from './types';
import { useRoom, useWakeLock } from './useRoom';

const Lobby: React.FC<{ room: RoomView }> = ({ room }) => (
  <div className="flex-1 flex items-center justify-center gap-[6vw]">
    <div className="bg-white p-[1.5vw] rounded-2xl">
      <QRCodeSVG value={joinAddress(room.code)} title="Scan to join" className="w-[26vw] h-[26vw] max-h-[55vh] max-w-[55vh]" />
    </div>
    <div className="flex flex-col gap-[2vh]">
      <p className="text-[2.5vw]">Scan to join, or go to<br /><strong>{siteAddress()}</strong></p>
      <p className="text-[2.5vw]">Game code<strong className="block font-display text-[9vw] leading-none tracking-[0.15em] text-arena-gold">{room.code}</strong></p>
    </div>
  </div>
);

const Question: React.FC<{ room: RoomView; answerEndsAt: number | null }> = ({ room, answerEndsAt }) => {
  const { question, lastAnswer, buzzed, phase } = room;
  if (!question) return null;
  return (
    <div className="flex-1 flex flex-col items-center justify-center text-center gap-[3vh]">
      <p className="flex items-center gap-[2vw] text-[1.8vw]">
        Question {question.number} of {question.total}
        <CategoryBadge category={question.category} />
      </p>
      {lastAnswer && (
        <p className="text-[2vw] text-slate-300">
          Last answer: <strong className="text-white"><LinkedText text={lastAnswer.text} link={lastAnswer.link ?? undefined} /></strong>
        </p>
      )}
      {question.text && (
        <h1 className={`font-bold leading-tight max-w-[88vw] ${question.text.length > 160 ? 'text-[2.8vw]' : 'text-[3.6vw]'}`}>
          <LinkedText text={question.text} link={question.link ?? undefined} />
        </h1>
      )}
      <div role="status" className="min-h-[16vh] flex items-center justify-center font-display uppercase text-[4vw]">
        {phase === 'ready' && 'Next question coming up'}
        {phase === 'open' && <span className="text-emerald-300 animate-pulse">Buzz now!</span>}
        {phase === 'buzzed' && buzzed && (
          <span className="px-[3vw] py-[1vh] rounded-2xl text-arena-slate" style={{ backgroundColor: teamColour(buzzed.teamId) }}>
            {buzzed.name}, {room.teams[buzzed.teamId].name}
            {answerEndsAt !== null && <span className="block text-[3vw]"><Countdown key={answerEndsAt} endsAt={answerEndsAt} /></span>}
          </span>
        )}
        {phase === 'revealed' && (
          <span className="text-emerald-300 text-[5vw]">
            {room.answer}
            {buzzed && <span className="block text-[2vw] text-white">Point to {room.teams[buzzed.teamId].name}</span>}
          </span>
        )}
      </div>
    </div>
  );
};

const BossBattle: React.FC<{ room: RoomView }> = ({ room }) => {
  const { list } = room;
  if (!list) return null;
  return (
    <div className="flex-1 flex flex-col items-center justify-center text-center gap-[3vh]">
      <p className="font-display uppercase text-[3vw] text-arena-gold">Boss Battle</p>
      <h1 className="font-bold leading-tight max-w-[88vw] text-[3.2vw]">{list.prompt}</h1>
      {room.phase === 'list' && (
        <p role="status" className="text-[2.4vw]"><TeamName team={room.teams[list.teamId]} /> to answer. {list.found.length} of {list.required} found.</p>
      )}
      <ul className="flex flex-wrap justify-center gap-[1.5vw] text-[2.4vw]">
        {(list.items ?? list.found).map((item) => (
          <li key={item} className={`px-[2vw] py-[1vh] rounded-xl ${list.found.includes(item) ? 'bg-emerald-300 text-arena-slate' : 'bg-arena-navy border-2 border-slate-500'}`}>{item}</li>
        ))}
      </ul>
    </div>
  );
};

const Finish: React.FC<{ room: RoomView }> = ({ room }) => {
  const { tie } = room;
  const winner = room.winnerTeamId === null ? null : room.teams[room.winnerTeamId];
  const guessing = room.phase === 'tie_guess';
  return (
    <div className="flex-1 flex flex-col items-center justify-center text-center gap-[3vh]">
      <h1 className="font-display uppercase text-[6vw] text-arena-gold">
        {guessing ? 'Tie-break' : winner ? 'Champions' : "It's a tie!"}
      </h1>
      {winner && <p className="font-display text-[8vw] leading-none" style={{ color: teamColour(winner.id) }}>{winner.name}</p>}
      {tie?.result && (
        <p className="text-[2.2vw]">
          {guessing && 'Equally close! '}The answer was {tie.result.answer}.{' '}
          {tie.result.guesses.map((g) => `${room.teams[g.teamId].name} guessed ${g.guess}.`).join(' ')}
        </p>
      )}
      {guessing && (
        <ul className="text-[2.6vw]">
          {room.tiedTeamIds.map((id) => (
            <li key={id}><TeamName team={room.teams[id]} /> {tie?.guessedTeamIds.includes(id) ? 'have guessed' : 'are thinking...'}</li>
          ))}
        </ul>
      )}
    </div>
  );
};

const RedCard: React.FC<{ type: string }> = ({ type }) => {
  const card = RED_CARD_CATEGORIES.flatMap((c) => c.cards).find((c) => c.type === type);
  if (!card) return null;
  return (
    <div role="alert" className="fixed inset-0 z-40 bg-red-700 text-white flex flex-col items-center justify-center text-center gap-[4vh] p-[6vw]">
      <h1 className="font-display uppercase text-[5vw] leading-tight">{card.title}</h1>
      <p className="text-[3vw]">{card.description}</p>
    </div>
  );
};

export const TvScreen: React.FC<{ code: string }> = ({ code }) => {
  const { room, answerEndsAt, status } = useRoom(code, 'tv', null);
  useWakeLock();
  if (!room || status === 'not_found') return <Waiting status={status} />;
  return (
    <main className="h-screen overflow-hidden bg-arena-slate text-white font-sans p-[2vw] flex flex-col">
      <ConnectionNotice status={status} />
      {room.phase === 'lobby' && <Lobby room={room} />}
      {room.question && <Question room={room} answerEndsAt={answerEndsAt} />}
      {room.list && <BossBattle room={room} />}
      {(room.phase === 'finished' || room.phase === 'tie_guess') && <Finish room={room} />}
      <ul className="flex gap-[1vw]">
        {room.teams.map((team) => (
          <li
            key={team.id}
            className={`flex-1 min-w-0 bg-arena-navy rounded-xl border-t-8 p-[1vw] ${team.locked ? 'opacity-50' : ''}`}
            style={{ borderColor: teamColour(team.id) }}
          >
            <span className="flex justify-between items-baseline gap-[1vw] text-[1.8vw]">
              <span className="truncate"><TeamName team={team} /></span>
              <strong className="font-display text-[3vw] leading-none">{team.score}</strong>
            </span>
            <span className="block truncate text-[1.4vw] text-slate-300">
              {team.locked ? 'Locked out' : team.players.map((p) => p.name).join(', ') || 'No players yet'}
            </span>
          </li>
        ))}
      </ul>
      {room.redCard && <RedCard type={room.redCard} />}
    </main>
  );
};
