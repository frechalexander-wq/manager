const API_BASE = '/api';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = localStorage.getItem('netscope_token');
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(txt || `HTTP ${res.status}`);
  }
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) return res.json();
  return (await res.text()) as unknown as T;
}

export const api = {
  setupStatus: () => request<any>('/setup/status'),
  setupComplete: (body: any) => request<any>('/setup/complete', { method: 'POST', body: JSON.stringify(body) }),
  listDevices: () => request<any[]>('/devices'),
  getDevice: (id: string) => request<any>(`/devices/${id}`),
  patchDevice: (id: string, body: any) => request<any>(`/devices/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  triggerDiscovery: () => request<any>('/scans/discovery', { method: 'POST' }),
  triggerVuln: () => request<any>('/scans/vuln', { method: 'POST' }),
  triggerMisconfig: () => request<any>('/scans/misconfig', { method: 'POST' }),
  listFindings: () => request<any[]>('/scans/findings'),
  metricsOverview: (window = '1h') => request<any>(`/metrics/overview?window=${window}`),
  deviceThroughput: (id: string, window = '1h') => request<any>(`/metrics/device/${id}/throughput?window=${window}`),
  triggerSpeedtest: (id: string, serverIp: string) =>
    request<any>(`/metrics/device/${id}/speedtest`, { method: 'POST', body: JSON.stringify({ server_ip: serverIp }) }),
  updatesSummary: () => request<any[]>('/updates/summary'),
  syncInventory: () => request<any>('/updates/sync-inventory', { method: 'POST' }),
  runUpdateJob: (body: any) => request<any>('/updates/run', { method: 'POST', body: JSON.stringify(body) }),
  openRdp: (id: string) => request<any>(`/remote/${id}/rdp`, { method: 'POST' }),
  listDashboards: () => request<any[]>('/dashboards'),
  saveDashboard: (id: string, body: any) => request<any>(`/dashboards/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  createDashboard: (body: any) => request<any>('/dashboards', { method: 'POST', body: JSON.stringify(body) }),
  listNetworks: () => request<any[]>('/settings/networks'),
  addNetwork: (body: any) => request<any>('/settings/networks', { method: 'POST', body: JSON.stringify(body) }),
  deleteNetwork: (id: string) => request<any>(`/settings/networks/${id}`, { method: 'DELETE' }),
  integrationCatalog: () => request<any[]>('/settings/integrations/catalog'),
  listIntegrations: () => request<any[]>('/settings/integrations'),
  saveIntegration: (body: any) => request<any>('/settings/integrations', { method: 'PUT', body: JSON.stringify(body) }),
  testIntegration: (body: any) => request<any>('/settings/integrations/test', { method: 'POST', body: JSON.stringify(body) }),
  auditLog: () => request<any[]>('/settings/audit'),
};

export function wsUrl(path: string): string {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/api${path}`;
}
