import React, { createContext, useContext, useState, ReactNode } from 'react';
import { JobMetadata, DeviceStatus } from '../services/api';

export type AppState =
  | 'IDLE'
  | 'ENTERING_CODE'
  | 'PREVIEW'
  | 'PRINTING'
  | 'SCANNING'
  | 'COPYING'
  | 'SUCCESS'
  | 'ERROR';

interface AppContextType {
  state: AppState;
  setState: (state: AppState) => void;
  currentJob: JobMetadata | null;
  setCurrentJob: (job: JobMetadata | null) => void;
  deviceStatus: DeviceStatus | null;
  setDeviceStatus: (status: DeviceStatus | null) => void;
  errorMessage: string | null;
  setErrorMessage: (message: string | null) => void;
  reset: () => void;
}

const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [state, setState] = useState<AppState>('IDLE');
  const [currentJob, setCurrentJob] = useState<JobMetadata | null>(null);
  const [deviceStatus, setDeviceStatus] = useState<DeviceStatus | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const reset = () => {
    setState('IDLE');
    setCurrentJob(null);
    setErrorMessage(null);
  };

  return (
    <AppContext.Provider
      value={{
        state,
        setState,
        currentJob,
        setCurrentJob,
        deviceStatus,
        setDeviceStatus,
        errorMessage,
        setErrorMessage,
        reset,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useAppContext = (): AppContextType => {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useAppContext must be used within AppProvider');
  }
  return context;
};

