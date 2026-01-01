import React, { useEffect } from 'react';
import { useAppContext } from '../state/AppContext';

const SuccessScreen: React.FC = () => {
  const { reset } = useAppContext();

  useEffect(() => {
    const timer = setTimeout(() => {
      reset();
    }, 5000);

    return () => clearTimeout(timer);
  }, [reset]);

  return (
    <div className="success-screen">
      <div className="icon">✅</div>
      <h2>Success!</h2>
      <p>Your document has been printed successfully</p>
      <p className="small">Returning to home in 5 seconds...</p>
      <button onClick={reset}>Return to Home</button>
    </div>
  );
};

export default SuccessScreen;

