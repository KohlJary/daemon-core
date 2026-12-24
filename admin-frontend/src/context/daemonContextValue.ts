import { createContext, useContext } from 'react';

export interface Daemon {
  id: string;
  label: string;           // Display label (e.g., "cass")
  name: string;            // Entity name for prompts (e.g., "Cass")
  created_at: string;
  kernel_version: string | null;
  status: string;
  activity_mode?: 'active' | 'dormant';  // Active = full temporal awareness, Dormant = sleeps until interaction
}

export interface DaemonContextType {
  currentDaemon: Daemon | null;
  availableDaemons: Daemon[];
  isLoading: boolean;
  error: string | null;
  setDaemon: (daemonId: string) => void;
  refreshDaemons: () => Promise<void>;
}

export const DaemonContext = createContext<DaemonContextType | null>(null);

export const DAEMON_KEY = 'cass_admin_daemon';

export function useDaemon() {
  const context = useContext(DaemonContext);
  if (!context) {
    throw new Error('useDaemon must be used within a DaemonProvider');
  }
  return context;
}

// Export the daemon ID for use in API client interceptor
export function getStoredDaemonId(): string | null {
  return localStorage.getItem(DAEMON_KEY);
}
