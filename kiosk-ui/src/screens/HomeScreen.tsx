import React, { useEffect } from 'react';
import { useAppContext } from '../state/AppContext';
import { getDeviceStatus } from '../services/api';
import './HomeScreen.css';

const HomeScreen: React.FC = () => {
  const { setState, setDeviceStatus, deviceStatus } = useAppContext();

  useEffect(() => {
    // Check device status on mount
    const checkStatus = async () => {
      try {
        const status = await getDeviceStatus();
        setDeviceStatus(status);
      } catch (error) {
        console.error('Failed to get device status:', error);
      }
    };

    checkStatus();
    const interval = setInterval(checkStatus, 10000); // Check every 10s

    return () => clearInterval(interval);
  }, [setDeviceStatus]);

  const printerOk = deviceStatus?.printer?.status === 'OK';
  const scannerOk = deviceStatus?.scanner?.status === 'OK';

  return (
    <div className="home-screen">
      <div className="header">
        <h1>WhatsApp Print Kiosk</h1>
        {deviceStatus && (
          <div className="status-indicators">
            <span className={`status ${printerOk ? 'ok' : 'error'}`}>
              🖨️ Printer: {deviceStatus.printer.status}
            </span>
            <span className={`status ${scannerOk ? 'ok' : 'error'}`}>
              📄 Scanner: {deviceStatus.scanner.status}
            </span>
          </div>
        )}
      </div>

      <div className="actions">
        <button
          className="action-button primary"
          onClick={() => setState('ENTERING_CODE')}
          disabled={!printerOk}
        >
          📱 Print from WhatsApp
        </button>

        <button
          className="action-button"
          onClick={() => setState('SCANNING')}
          disabled={!scannerOk}
        >
          📄 Scan to WhatsApp
        </button>

        <button
          className="action-button"
          onClick={() => setState('COPYING')}
          disabled={!printerOk || !scannerOk}
        >
          🖨️ Copy Documents
        </button>
      </div>

      <div className="instructions">
        <p>Send your document via WhatsApp to get a pickup code</p>
        <p>Or use scan/copy features directly</p>
      </div>
    </div>
  );
};

export default HomeScreen;

