import React, { useEffect, useState } from 'react';
import { RefreshCw, Play, ShieldCheck } from 'lucide-react';
import { api, wsUrl } from '../api/client';
import { useI18n } from '../i18n';

export const UpdatesPage: React.FC = () => {
  const { t } = useI18n();
  const [items, setItems] = useState<any[]>([]);
  const [logs, setLogs] = useState<string[]>([]);
  const [runningJob, setRunningJob] = useState<string | null>(null);

  const load = () => api.updatesSummary().then(setItems).catch(() => {});

  useEffect(() => {
    load();
  }, []);

  const triggerPlaybook = async (device: any, apply: boolean, checkMode: boolean) => {
    const isWin = (device.os_family || '').toLowerCase().startsWith('windows');
    const isMac = ['macos', 'darwin', 'mac os x'].includes((device.os_family || '').toLowerCase());
    const playbook = apply
      ? isWin
        ? 'apply_updates_windows.yml'
        : 'apply_updates_linux.yml'
      : isWin
      ? 'check_updates_windows.yml'
      : isMac
      ? 'check_updates_macos.yml'
      : 'check_updates_linux.yml';

    const res = await api.runUpdateJob({
      device_ids: [device.device_id],
      playbook,
      check_mode: checkMode,
    });
    setRunningJob(res.job_id);
    setLogs([`[Job ${res.job_id}] Running ${playbook} (check_mode=${checkMode})...`]);
    const ws = new WebSocket(wsUrl(`/updates/jobs/${res.job_id}/stream`));
    ws.onmessage = (ev) => setLogs((prev) => [...prev, ev.data]);
    ws.onclose = () => {
      setRunningJob(null);
      load();
    };
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-semibold">{t('nav.updates')}</h2>
        <button
          onClick={() => api.syncInventory()}
          className="flex items-center gap-2 rounded-lg bg-slate-800 px-3 py-1.5 text-sm hover:bg-slate-700"
        >
          <RefreshCw className="h-4 w-4" /> {t('updates.syncInventory')}
        </button>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {items.map((item) => (
          <div key={item.device_id} className="rounded-xl border border-slate-800 bg-slate-900 p-4">
            <div className="flex items-start justify-between">
              <div>
                <div className="font-semibold">{item.name}</div>
                <div className="font-mono text-xs text-slate-400">
                  {item.ip} · {item.os_version || item.os_family || 'unknown'}
                </div>
              </div>
              <span className="rounded-full bg-sky-500/20 px-2.5 py-0.5 text-xs font-semibold text-sky-300">
                {item.pending_total} pending
              </span>
            </div>

            {item.reboot_required && (
              <div className="mt-2 inline-block rounded bg-amber-500/20 px-2 py-0.5 text-xs text-amber-300">
                {t('updates.rebootRequired')}
              </div>
            )}

            <div className="mt-4 flex flex-wrap gap-2">
              <button
                onClick={() => triggerPlaybook(item, false, false)}
                className="flex items-center gap-1 rounded bg-slate-800 px-2.5 py-1.5 text-xs hover:bg-slate-700"
              >
                <ShieldCheck className="h-3.5 w-3.5" /> {t('updates.checkAll')}
              </button>
              {!item.read_only ? (
                <>
                  <button
                    onClick={() => triggerPlaybook(item, true, true)}
                    className="flex items-center gap-1 rounded bg-amber-600/20 px-2.5 py-1.5 text-xs text-amber-300 hover:bg-amber-600/30"
                  >
                    <Play className="h-3.5 w-3.5" /> {t('updates.dryRun')}
                  </button>
                  <button
                    onClick={() => triggerPlaybook(item, true, false)}
                    className="flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
                  >
                    <Play className="h-3.5 w-3.5" /> {t('updates.apply')}
                  </button>
                </>
              ) : (
                <span className="self-center text-xs text-slate-400">{t('updates.readOnlyMac')}</span>
              )}
            </div>
          </div>
        ))}
      </div>

      {logs.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-black p-4">
          <div className="mb-2 text-xs font-semibold text-sky-400">
            Live Ansible Output {runningJob ? `(${runningJob})` : ''}
          </div>
          <pre className="max-h-72 overflow-y-auto font-mono text-xs text-slate-300">
            {logs.join('\n')}
          </pre>
        </div>
      )}
    </div>
  );
};
