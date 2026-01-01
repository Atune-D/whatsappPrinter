import React, { useState } from 'react';
import { useAppContext } from '../state/AppContext';
import { confirmPrint, startPrint } from '../services/api';

const PreviewScreen: React.FC = () => {
  const { currentJob, setState, setErrorMessage, reset } = useAppContext();
  const [loading, setLoading] = useState(false);

  const handleConfirm = async () => {
    if (!currentJob) return;

    setLoading(true);
    try {
      const printData = await confirmPrint(currentJob.job_id, currentJob.pickup_code);
      const printResult = await startPrint(
        currentJob.job_id,
        currentJob.pickup_code,
        printData.print_token,
        printData.document_url,
        printData.cups_options
      );
      
      // Store print ID for status polling
      localStorage.setItem('current_print_id', printResult.local_print_id);
      setState('PRINTING');
    } catch (error: any) {
      setErrorMessage(error.response?.data?.detail || 'Failed to start print');
      setState('ERROR');
    } finally {
      setLoading(false);
    }
  };

  if (!currentJob) {
    reset();
    return null;
  }

  return (
    <div className="preview-screen">
      <h2>Confirm Print</h2>
      <div className="preview">
        {currentJob.preview_url && (
          <img src={currentJob.preview_url} alt="Preview" style={{ maxWidth: '400px' }} />
        )}
      </div>
      <div className="job-info">
        <p><strong>File:</strong> {currentJob.filename}</p>
        <p><strong>Pages:</strong> {currentJob.page_count}</p>
      </div>
      <div className="buttons">
        <button onClick={handleConfirm} disabled={loading} className="primary">
          {loading ? 'Starting...' : 'Confirm & Print'}
        </button>
        <button onClick={reset}>Cancel</button>
      </div>
    </div>
  );
};

export default PreviewScreen;

