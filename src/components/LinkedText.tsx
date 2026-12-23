import React from 'react';
import { splitLink } from '../utils/answerLink';

// Text with its linking word lit up.
export const LinkedText: React.FC<{ text: string; link?: string }> = ({ text, link }) => {
  const [before, lit, after] = splitLink(text, link);
  return (
    <>
      {before}
      {lit && <mark className="bg-transparent text-arena-gold underline decoration-2 underline-offset-4">{lit}</mark>}
      {after}
    </>
  );
};
