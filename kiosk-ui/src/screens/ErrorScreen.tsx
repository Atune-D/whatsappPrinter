import React from 'react';
import { useAppContext } from '../state/AppContext';

const ErrorScreen: React.FC = () => {
  const { errorMessage, reset } = useAppContext();

  return (
    <div className="error-screen">
      <div className="icon">❌</div>
      <h2>Error</h2>
      <p>{errorMessage || 'An error occurred'}</p>
      <div className="buttons">
        <button onClick={reset}>Return to Home</button>
      </div>
    </div>
  );
};

export default ErrorScreen;

