import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || 'http://localhost:8000';
const CONTROLLER_URL = process.env.REACT_APP_CONTROLLER_URL || 'http://localhost:7777';

// Backend API client
export const backendApi = axios.create({
  baseURL: BACKEND_URL,
  timeout: 30000,
});

// Controller API client
export const controllerApi = axios.create({
  baseURL: CONTROLLER_URL,
  timeout: 30000,
});

export interface JobMetadata {
  job_id: string;
  pickup_code: string;
  state: string;
  filename: string;
  page_count: number;
  created_at: string;
  expires_at: string;
  preview_url?: string;
  is_warning: boolean;
}

export interface ConfirmPrintResponse {
  print_token: string;
  document_url: string;
  cups_options: Record<string, any>;
}

export interface PrintStatus {
  local_print_id: string;
  status: string;
  progress?: number;
  error_code?: string;
  error_message?: string;
}

export interface DeviceStatus {
  printer: {
    status: string;
    message?: string;
  };
  scanner: {
    status: string;
    message?: string;
  };
  queue_depth: number;
}

// Backend API methods
export const lookupJob = async (pickupCode: string): Promise<JobMetadata> => {
  const response = await backendApi.post('/api/kiosk/jobs/lookup', {
    pickup_code: pickupCode,
  });
  return response.data.job;
};

export const confirmPrint = async (
  jobId: string,
  pickupCode: string
): Promise<ConfirmPrintResponse> => {
  const response = await backendApi.post(
    `/api/kiosk/jobs/${jobId}/confirm-print`,
    { pickup_code: pickupCode }
  );
  return response.data;
};

// Controller API methods
export const getDeviceStatus = async (): Promise<DeviceStatus> => {
  const response = await controllerApi.get('/devices/status');
  return response.data;
};

export const startPrint = async (
  jobId: string,
  pickupCode: string,
  printToken: string,
  documentUrl: string,
  cupsOptions: Record<string, any>
): Promise<{ local_print_id: string; status: string }> => {
  const response = await controllerApi.post('/print/start', {
    job_id: jobId,
    pickup_code: pickupCode,
    print_token: printToken,
    document_url: documentUrl,
    cups_options: cupsOptions,
  });
  return response.data;
};

export const getPrintStatus = async (localPrintId: string): Promise<PrintStatus> => {
  const response = await controllerApi.get(`/print/status/${localPrintId}`);
  return response.data;
};

export const startScan = async (
  mode: string,
  sessionId: string,
  phoneNumber?: string
): Promise<{ local_scan_id: string; status: string }> => {
  const response = await controllerApi.post('/scan/start', {
    mode,
    session_id: sessionId,
    phone_number: phoneNumber,
  });
  return response.data;
};

export const getScanStatus = async (localScanId: string): Promise<any> => {
  const response = await controllerApi.get(`/scan/status/${localScanId}`);
  return response.data;
};

