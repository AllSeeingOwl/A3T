import { useCallback, useEffect, useRef, useState } from 'react';
import { socketAddress } from './api';
import { RoomView, Send } from './types';

export type RoomStatus = 'connecting' | 'live' | 'not_found' | 'refused';

const PING_EVERY = 20_000;
const PONG_WITHIN = 8_000;
const RETRY_AT_MOST = 5_000;
const CLOSE_NOT_FOUND = 4404;
const CLOSE_REFUSED = 4403;

// Keeps one screen connected to its game, reconnecting whenever the connection drops.
export const useRoom = (code: string, role: RoomView['role'], key: string | null) => {
  const [room, setRoom] = useState<RoomView | null>(null);
  const [answerEndsAt, setAnswerEndsAt] = useState<number | null>(null);
  const [status, setStatus] = useState<RoomStatus>('connecting');
  const [error, setError] = useState<string | null>(null);
  const socketRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    let stopped = false;
    let failures = 0;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let noPong: ReturnType<typeof setTimeout> | undefined;

    const connect = () => {
      clearTimeout(retry);
      const socket = new WebSocket(socketAddress(code));
      socketRef.current = socket;

      socket.onopen = () => socket.send(JSON.stringify({ type: 'hello', role, key }));
      socket.onmessage = (event) => {
        clearTimeout(noPong);
        const message = JSON.parse(event.data);
        if (message.type === 'room') {
          const next = message.room as RoomView;
          failures = 0;
          setRoom(next);
          setAnswerEndsAt(next.answerMsLeft === null ? null : Date.now() + next.answerMsLeft);
          setStatus('live');
          setError(null);
        } else if (message.type === 'closed') {
          // Turned away: hang up and don't retry.
          socketRef.current = null;
          socket.close();
          setStatus(message.reason === 'refused' ? 'refused' : 'not_found');
        } else if (message.type === 'error') {
          setError(message.message);
        }
      };
      socket.onclose = (event) => {
        if (stopped || socketRef.current !== socket) return;
        clearTimeout(noPong);
        if (event.code === CLOSE_NOT_FOUND || event.code === CLOSE_REFUSED) {
          setStatus(event.code === CLOSE_REFUSED ? 'refused' : 'not_found');
          return;
        }
        setStatus('connecting');
        failures += 1;
        retry = setTimeout(connect, Math.min(RETRY_AT_MOST, 250 * 2 ** failures));
      };
    };

    const reconnect = () => {
      const old = socketRef.current;
      socketRef.current = null;
      old?.close();
      setStatus('connecting');
      connect();
    };

    // A phone that slept can hold a dead connection that still looks open.
    const check = () => {
      const socket = socketRef.current;
      if (socket?.readyState !== WebSocket.OPEN) return;
      socket.send(JSON.stringify({ type: 'ping' }));
      clearTimeout(noPong);
      noPong = setTimeout(reconnect, PONG_WITHIN);
    };
    const onReturn = () => {
      if (document.visibilityState === 'visible') check();
    };

    connect();
    const pings = setInterval(check, PING_EVERY);
    document.addEventListener('visibilitychange', onReturn);
    window.addEventListener('online', onReturn);
    return () => {
      stopped = true;
      clearTimeout(retry);
      clearTimeout(noPong);
      clearInterval(pings);
      document.removeEventListener('visibilitychange', onReturn);
      window.removeEventListener('online', onReturn);
      socketRef.current?.close();
    };
  }, [code, role, key]);

  const send = useCallback<Send>((message) => {
    const socket = socketRef.current;
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
  }, []);

  return { room, answerEndsAt, status, error, send };
};

// Stops the screen dimming mid-game, where the browser allows it.
export const useWakeLock = () => {
  useEffect(() => {
    let lock: WakeLockSentinel | undefined;
    let stopped = false;
    const request = async () => {
      if (document.visibilityState !== 'visible' || !('wakeLock' in navigator)) return;
      try {
        lock = await navigator.wakeLock.request('screen');
        if (stopped) void lock.release();
      } catch {
        // Refused, for example on low battery. The game still works.
      }
    };
    void request();
    document.addEventListener('visibilitychange', request);
    return () => {
      stopped = true;
      document.removeEventListener('visibilitychange', request);
      void lock?.release();
    };
  }, []);
};
