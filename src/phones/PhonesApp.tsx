import React from 'react';
import { PhoneScreen } from './api';
import { HostScreen } from './HostScreen';
import { PlayerScreen } from './PlayerScreen';
import { StartScreen } from './StartScreen';
import { TvScreen } from './TvScreen';

export const PhonesApp: React.FC<{ screen: PhoneScreen }> = ({ screen }) => {
  switch (screen.name) {
    case 'host': return <HostScreen code={screen.code} />;
    case 'tv': return <TvScreen code={screen.code} />;
    case 'join': return <PlayerScreen code={screen.code} />;
    case 'play': return <StartScreen />;
  }
};
