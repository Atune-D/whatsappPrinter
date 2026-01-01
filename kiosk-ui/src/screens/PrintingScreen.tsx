import React, { useEffect, useState } from 'react';
import { useAppContext } from '../state/AppContext';
import { getPrintStatus } from '../services/api';

const PrintingScreen: React.FC = () => {
  const { state, setState, setErrorMessage } = useAppContext();
  const [status, setStatus] = useState('QUEUED');
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    const printId = localStorage.getItem('current_print_id');
    if (!printId) {
      setState('ERROR');
      setErrorMessage('Print ID not found');
      return;
    }

    const pollStatus = async () => {
      try {
        const statusData = await getPrintStatus(printId);
        setStatus(statusData.status);
        setProgress(statusData.progress || 0);

        if (statusData.status === 'COMPLETED') {
          localStorage.removeItem('current_print_id');
          setState('SUCCESS');
        } else if (statusData.status === 'FAILED') {
          localStorage.removeItem('current_print_id');
          setErrorMessage(statusData.error_message || 'Print failed');
          setState('ERROR');
        }
      } catch (error) {
        console.error('Failed to get status:', error);
      }
    };

    const interval = setInterval(pollStatus, 1000);
    pollStatus();

    return () => clearInterval(interval);
  }, [setState, setErrorMessage]);

  return (
    <div className="printing-screen">
      <h2>{state === 'PRINTING' ? '🖨️ Printing...' : '📄 Processing...'}</h2>
      <div className="status">
        <p>Status: {status}</p>
        <div className="progress-bar">
          <div className="progress" style={{ width: `${progress * 100}%` }}></div>
        </div>
      </div>
      <p className="message">Please wait...</p>
    </div>
  );
};

export default PrintingScreen;

