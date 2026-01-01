import React from 'react';
import { AppProvider, useAppContext } from './state/AppContext';
import HomeScreen from './screens/HomeScreen';
import CodeEntryScreen from './screens/CodeEntryScreen';
import PreviewScreen from './screens/PreviewScreen';
import PrintingScreen from './screens/PrintingScreen';
import SuccessScreen from './screens/SuccessScreen';
import ErrorScreen from './screens/ErrorScreen';
import './App.css';

const AppContent: React.FC = () => {
  const { state } = useAppContext();

  // Route to appropriate screen based on state
  switch (state) {
    case 'IDLE':
      return <HomeScreen />;
    case 'ENTERING_CODE':
      return <CodeEntryScreen />;
    case 'PREVIEW':
      return <PreviewScreen />;
    case 'PRINTING':
    case 'SCANNING':
    case 'COPYING':
      return <PrintingScreen />;
    case 'SUCCESS':
      return <SuccessScreen />;
    case 'ERROR':
      return <ErrorScreen />;
    default:
      return <HomeScreen />;
  }
};

const App: React.FC = () => {
  return (
    <AppProvider>
      <div className="App">
        <AppContent />
      </div>
    </AppProvider>
  );
};

export default App;

