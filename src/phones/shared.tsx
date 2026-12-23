import React, { useEffect, useState } from 'react';
import { CATEGORY_STYLES, DEFAULT_CATEGORY_STYLE } from '../utils/categoryStyles';
import { RoomStatus } from './useRoom';
import { teamColour } from './teamColour';

export const Page: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <main className="min-h-screen bg-arena-slate text-white font-sans p-4 w-full max-w-lg mx-auto flex flex-col gap-4">
    {children}
  </main>
);

export const BigButton: React.FC<React.ButtonHTMLAttributes<HTMLButtonElement>> = ({ className = '', ...props }) => (
  <button
    type="button"
    className={`w-full min-h-14 px-4 py-3 rounded-xl font-display uppercase tracking-wider text-xl transition-colors disabled:opacity-40 disabled:cursor-not-allowed focus-visible:ring-2 focus-visible:ring-white focus:outline-none ${className}`}
    {...props}
  />
);

export const inputClass =
  'w-full bg-arena-navy border-2 border-slate-600 rounded-xl px-4 py-3 text-lg text-white focus:border-arena-gold focus:outline-none';

export const ErrorText: React.FC<{ children: string | null }> = ({ children }) =>
  children ? <p role="alert" className="text-red-300 bg-red-950 border border-arena-crimson rounded-lg p-3">{children}</p> : null;

export const CategoryBadge: React.FC<{ category: string; className?: string }> = ({ category, className = '' }) => (
  <span className={`px-3 py-1 rounded font-display uppercase ${(CATEGORY_STYLES[category] ?? DEFAULT_CATEGORY_STYLE).badgeBg} ${className}`}>
    {category}
  </span>
);

export const TeamName: React.FC<{ team: { id: number; name: string } }> = ({ team }) => (
  <span className="font-bold" style={{ color: teamColour(team.id) }}>{team.name}</span>
);

export const Countdown: React.FC<{ endsAt: number }> = ({ endsAt }) => {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 100);
    return () => clearInterval(timer);
  }, []);
  const left = Math.max(0, Math.ceil((endsAt - now) / 1000));
  return <span role="timer">{left > 0 ? left : "Time's up"}</span>;
};

export const ConnectionNotice: React.FC<{ status: RoomStatus }> = ({ status }) =>
  status === 'connecting' ? (
    <p role="status" className="fixed top-0 inset-x-0 z-50 bg-arena-amber text-arena-slate text-center font-bold p-2">
      Reconnecting...
    </p>
  ) : null;

export const Waiting: React.FC<{ status: RoomStatus }> = ({ status }) => (
  <Page>
    {status === 'not_found' ? (
      <>
        <h1 className="text-3xl font-display uppercase mt-12">Game not found</h1>
        <p role="alert" className="text-lg">Check the code. If it was right, the game has ended.</p>
        <a href="?play" className="underline text-arena-gold text-lg">Back to the start</a>
      </>
    ) : (
      <p role="status" className="text-xl mt-12">
        Connecting to the game... The server can take up to two minutes to wake up.
      </p>
    )}
  </Page>
);
