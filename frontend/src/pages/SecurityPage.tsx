import React, { useEffect, useState } from 'react';
import { ShieldAlert, Download } from 'lucide-react';
import { api } from '../api/client';
import { useI18n } from '../i18n';

export const SecurityPage: React.FC = () => {
  const { t, locale } = useI18n();
  const [findings, setFindings] = useState<any[]>([]);
  const [msg, setMsg] = useState('');

  useEffect(() => {
    api.listFindings().then(setFindings).catch(() => {});
  }, []);

  const badge = (sev: string) => {
    const map: Record<string, string> = {
      critical: 'bg-rose-500/20 text-rose-400 border-rose-500/40',
      high: 'bg-orange-500/20 text-orange-400 border-orange-500/40',
      medium: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
      low: 'bg-sky-500/20 text-sky-300 border-sky-500/40',
      info: 'bg-slate-700 text-slate-300 border-slate-600',
    };
    return map[sev] || map.info;
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-xl font-semibold">
          <ShieldAlert className="h-5 w-5 text-amber-400" /> {t('nav.security')}
        </h2>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={async () => { await api.triggerMisconfig(); setMsg('Misconfig check queued'); }}
            className="rounded-lg bg-slate-800 px-3 py-1.5 text-sm hover:bg-slate-700"
          >
            {t('security.misconfigScan')}
          </button>
          <button
            onClick={async () => { await api.triggerVuln(); setMsg('Vulnerability scan queued'); }}
            className="rounded-lg bg-sky-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-sky-500"
          >
            {t('security.vulnScan')}
          </button>
          <a
            href="/api/scans/report?fmt=html"
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1 rounded-lg border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800"
          >
            <Download className="h-4 w-4" /> HTML
          </a>
          <a
            href="/api/scans/report?fmt=json"
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1 rounded-lg border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800"
          >
            <Download className="h-4 w-4" /> JSON
          </a>
        </div>
      </div>

      {msg && <div className="rounded-lg bg-sky-950/60 px-4 py-2 text-sm text-sky-200">{msg}</div>}

      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">{t('security.severity')}</th>
              <th className="px-4 py-3">{t('devices.hostname')}</th>
              <th className="px-4 py-3">{t('security.finding')}</th>
              <th className="px-4 py-3">{t('security.remediation')}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {findings.map((f) => (
              <tr key={f.id}>
                <td className="px-4 py-3">
                  <span className={`rounded border px-2 py-0.5 text-xs uppercase ${badge(f.severity)}`}>
                    {f.severity}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <div className="font-medium">{f.device_name}</div>
                  <div className="font-mono text-xs text-slate-400">{f.device_ip}</div>
                </td>
                <td className="px-4 py-3">
                  <div className="font-medium">{locale === 'de' && f.title_de ? f.title_de : f.title}</div>
                  <div className="text-xs text-slate-400">{f.identifier} · {f.source}</div>
                </td>
                <td className="px-4 py-3 text-xs text-slate-300">{f.remediation || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
