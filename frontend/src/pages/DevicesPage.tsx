import React, { useEffect, useState } from 'react';
import { RefreshCw, Terminal, Monitor, Gauge, CheckCircle2 } from 'lucide-react';
import { api } from '../api/client';
import { useI18n } from '../i18n';
import { TerminalModal } from '../components/TerminalModal';
import { VncModal } from '../components/VncModal';

export const DevicesPage: React.FC = () => {
  const { t } = useI18n();
  const [devices, setDevices] = useState<any[]>([]);
  const [sshTarget, setSshTarget] = useState<any>(null);
  const [vncTarget, setVncTarget] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState('');

  const load = () => api.listDevices().then(setDevices).catch(() => {});

  useEffect(() => {
    load();
  }, []);

  const startDiscovery = async () => {
    setBusy(true);
    try {
      await api.triggerDiscovery();
      setToast('Discovery scan queued');
    } finally {
      setBusy(false);
    }
  };

  const openRdp = async (d: any) => {
    try {
      const res = await api.openRdp(d.id);
      if (res.url) window.open(res.url, '_blank', 'noopener');
    } catch (err: any) {
      setToast(err.message);
    }
  };

  const runIperf = async (d: any) => {
    const srv = prompt('NetScope iperf3 server IP:', window.location.hostname);
    if (!srv) return;
    try {
      const res = await api.triggerSpeedtest(d.id, srv);
      setToast(`iperf3 ${d.display_name}: RX ${res.rx_mbps} / TX ${res.tx_mbps} Mbit/s`);
    } catch (err: any) {
      setToast(err.message);
    }
  };

  const markFirmware = async (d: any) => {
    await api.patchDevice(d.id, { mark_firmware_checked: true });
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-semibold">{t('nav.devices')} ({devices.length})</h2>
        <button
          onClick={startDiscovery}
          disabled={busy}
          className="flex items-center gap-2 rounded-lg bg-sky-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-sky-500 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${busy ? 'animate-spin' : ''}`} />
          {t('devices.scanNow')}
        </button>
      </div>

      {toast && (
        <div className="rounded-lg border border-sky-700 bg-sky-950/60 px-4 py-2 text-sm text-sky-200">
          {toast}
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">{t('devices.hostname')}</th>
              <th className="px-4 py-3">{t('devices.ip')}</th>
              <th className="px-4 py-3">{t('devices.type')}</th>
              <th className="px-4 py-3">{t('devices.os')}</th>
              <th className="px-4 py-3">{t('devices.risk')}</th>
              <th className="px-4 py-3">{t('devices.remote')}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {devices.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                  {t('devices.noDevices')}
                </td>
              </tr>
            ) : (
              devices.map((d) => (
                <tr key={d.id} className="hover:bg-slate-800/40">
                  <td className="px-4 py-3 font-medium">
                    <div className="flex items-center gap-2">
                      <span className={`h-2.5 w-2.5 rounded-full ${d.online ? 'bg-emerald-400' : 'bg-slate-600'}`} />
                      <div>
                        <div>{d.display_name}</div>
                        <div className="font-mono text-xs text-slate-400">{d.mac || '—'}</div>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{d.ip || '—'}</td>
                  <td className="px-4 py-3">
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-xs">{d.device_type}</span>
                    {d.switch_port && (
                      <div className="mt-1 text-[11px] text-slate-400">Port {d.switch_port}</div>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-300">
                    <div>{d.os_version || d.os_family || '—'}</div>
                    {d.firmware_version && (
                      <div className="text-sky-400">FW: {d.firmware_version}</div>
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono font-bold">
                    <span className={d.risk_score >= 40 ? 'text-rose-400' : 'text-emerald-400'}>
                      {d.risk_score}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1.5">
                      {d.remote_capabilities?.ssh && (
                        <button
                          onClick={() => setSshTarget(d)}
                          className="flex items-center gap-1 rounded bg-slate-800 px-2 py-1 text-xs text-sky-300 hover:bg-slate-700"
                        >
                          <Terminal className="h-3.5 w-3.5" /> SSH
                        </button>
                      )}
                      {d.remote_capabilities?.vnc && (
                        <button
                          onClick={() => setVncTarget(d)}
                          className="flex items-center gap-1 rounded bg-slate-800 px-2 py-1 text-xs text-emerald-300 hover:bg-slate-700"
                        >
                          <Monitor className="h-3.5 w-3.5" /> VNC
                        </button>
                      )}
                      {d.remote_capabilities?.rdp && (
                        <button
                          onClick={() => openRdp(d)}
                          className="flex items-center gap-1 rounded bg-slate-800 px-2 py-1 text-xs text-violet-300 hover:bg-slate-700"
                        >
                          <Monitor className="h-3.5 w-3.5" /> RDP
                        </button>
                      )}
                      <button
                        onClick={() => runIperf(d)}
                        title={t('devices.speedtest')}
                        className="flex items-center gap-1 rounded bg-slate-800 px-2 py-1 text-xs text-amber-300 hover:bg-slate-700"
                      >
                        <Gauge className="h-3.5 w-3.5" /> iperf3
                      </button>
                      {['printer', 'camera', 'iot', 'ap'].includes(d.device_type) && (
                        <button
                          onClick={() => markFirmware(d)}
                          title={t('devices.firmwareChecked')}
                          className="flex items-center gap-1 rounded bg-slate-800 px-2 py-1 text-xs text-slate-300 hover:bg-slate-700"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" /> FW
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {sshTarget && <TerminalModal device={sshTarget} onClose={() => setSshTarget(null)} />}
      {vncTarget && <VncModal device={vncTarget} onClose={() => setVncTarget(null)} />}
    </div>
  );
};
