import { useState, useEffect, useCallback } from 'react';
import type { ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';
import { useAuth } from './authContextValue';
import { DaemonContext, DAEMON_KEY } from './daemonContextValue';
import type { Daemon } from './daemonContextValue';

export function DaemonProvider({ children }: { children: ReactNode }) {
  const [currentDaemon, setCurrentDaemon] = useState<Daemon | null>(null);
  const [availableDaemons, setAvailableDaemons] = useState<Daemon[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const { isAdmin } = useAuth();

  const fetchDaemons = useCallback(async () => {
    try {
      setError(null);
      // Admins see all daemons, non-admins see Cass + their own daemons
      const endpoint = isAdmin ? '/admin/daemons' : '/admin/daemons/mine';
      const response = await api.get(endpoint);
      const daemons: Daemon[] = response.data.daemons;
      setAvailableDaemons(daemons);

      // Restore saved daemon or use first available
      const savedDaemonId = localStorage.getItem(DAEMON_KEY);
      const savedDaemon = daemons.find((d) => d.id === savedDaemonId);

      if (savedDaemon) {
        setCurrentDaemon(savedDaemon);
      } else if (daemons.length > 0) {
        // Default to first daemon (usually "cass")
        setCurrentDaemon(daemons[0]);
        localStorage.setItem(DAEMON_KEY, daemons[0].id);
      }
    } catch (err) {
      console.error('Failed to fetch daemons:', err);
      setError('Failed to load daemons');
    } finally {
      setIsLoading(false);
    }
  }, [isAdmin]);

  // Load daemons on mount and when admin status changes
  useEffect(() => {
    fetchDaemons();
  }, [fetchDaemons]);

  const setDaemon = useCallback(
    (daemonId: string) => {
      const daemon = availableDaemons.find((d) => d.id === daemonId);
      if (daemon) {
        setCurrentDaemon(daemon);
        localStorage.setItem(DAEMON_KEY, daemonId);
        // Invalidate all queries to refetch with new daemon
        queryClient.invalidateQueries();
      }
    },
    [availableDaemons, queryClient]
  );

  const refreshDaemons = useCallback(async () => {
    setIsLoading(true);
    await fetchDaemons();
  }, [fetchDaemons]);

  return (
    <DaemonContext.Provider
      value={{
        currentDaemon,
        availableDaemons,
        isLoading,
        error,
        setDaemon,
        refreshDaemons,
      }}
    >
      {children}
    </DaemonContext.Provider>
  );
}
