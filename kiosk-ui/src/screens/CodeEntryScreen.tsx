import React, { useState } from 'react';
import { useAppContext } from '../state/AppContext';
import { lookupJob } from '../services/api';

const CodeEntryScreen: React.FC = () => {
  const { setState, setCurrentJob, setErrorMessage, reset } = useAppContext();
  const [code, setCode] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async () => {
    if (code.length !== 6) {
      alert('Code must be 6 digits');
      return;
    }

    setLoading(true);
    try {
      const job = await lookupJob(code);
      setCurrentJob(job);
      setState('PREVIEW');
    } catch (error: any) {
      setErrorMessage(error.response?.data?.detail || 'Code not found');
      setState('ERROR');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="code-entry-screen">
      <h2>Enter Pickup Code</h2>
      <input
        type="text"
        value={code}
        onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
        placeholder="000000"
        maxLength={6}
        style={{ fontSize: '2em', textAlign: 'center' }}
        disabled={loading}
      />
      <div className="buttons">
        <button onClick={handleSubmit} disabled={loading || code.length !== 6}>
          {loading ? 'Loading...' : 'Continue'}
        </button>
        <button onClick={reset}>Cancel</button>
      </div>
    </div>
  );
};

export default CodeEntryScreen;

