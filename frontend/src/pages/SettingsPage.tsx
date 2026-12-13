import React, { useEffect, useState } from 'react';
import { Download, Trash2, Plus } from 'lucide-react';
import { api } from '../api/client';
import { useI18n } from '../i18n';

export const SettingsPage: React.FC = () => {
  const { t } = useI18n();
  const [networks, setNetworks] = useState<any[]>([]);
  const [integrations, setIntegrations] = useState<any[]>([]);
  const [audit, setAudit] = useState<any[]>([]);
  const [name, setName] = useState('');
  const [cidr, setCidr] = useState('');
  const [vlan, setVlan] = useState('');

  const load = () => {
    api.listNetworks().then(setNetworks).catch(() => {});
    api.listIntegrations().then(setIntegrations).catch(() => {});
    api.auditLog().then(setAudit).catch(() => {});
  };

  useEffect(load, []);

  const addNet = async () => {
    if (!name || !cidr) return;
    await api.addNetwork({ name, cidr, vlan_id: vlan ? Number(vlan) : null });
    setName('');
    setCidr('');
    setVlan('');
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">{t('nav.settings')}</h2>
        <a
          href="/api/settings/profile/export"
          className="flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800"
        >
          <Download className="h-4 w-4" /> {t('settings.exportProfile')}
        </a>
      </div>

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-4">
        <h3 className="mb-3 font-semibold">{t('settings.networks')}</h3>
        <div className="mb-3 flex flex-wrap gap-2">
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="LAN / IoT" className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm" />
          <input value={cidr} onChange={(e) => setCidr(e.target.value)} placeholder="192.168.10.0/24" className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-sm" />
          <input value={vlan} onChange={(e) => setVlan(e.target.value)} placeholder="VLAN" className="w-24 rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm" />
          <button onClick={addNet} className="flex items-center gap-1 rounded bg-sky-600 px-3 py-1.5 text-sm text-white">
            <Plus className="h-4 w-4" /> Add
          </button>
        </div>
        <div className="space-y-2 text-sm">
          {networks.map((n) => (
            <div key={n.id} className="flex items-center justify-between rounded bg-slate-950/60 px-3 py-2">
              <span>
                <strong>{n.name}</strong> — <code className="text-sky-300">{n.cidr}</code>
                {n.vlan_id ? ` (VLAN ${n.vlan_id})` : ''}
              </span>
              <button onClick={async () => { await api.deleteNetwork(n.id); load(); }} className="text-rose-400 hover:text-rose-300">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-4">
        <h3 className="mb-3 font-semibold">{t('settings.integrations')}</h3>
        <div className="grid gap-2 md:grid-cols-2 text-sm">
          {integrations.map((i) => (
            <div key={i.id} className="rounded bg-slate-950/60 p-3">
              <div className="flex justify-between">
                <span className="font-semibold">{i.category} / {i.name}</span>
                <span className={i.enabled ? 'text-emerald-400' : 'text-slate-500'}>
                  {i.enabled ? 'Active' : 'Disabled'}
                </span>
              </div>
              {i.last_error && <div className="mt-1 text-xs text-rose-400">{i.last_error}</div>}
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-4">
        <h3 className="mb-3 font-semibold">{t('settings.auditLog')}</h3>
        <div className="max-h-64 space-y-1 overflow-y-auto font-mono text-xs text-slate-300">
          {audit.map((a) => (
            <div key={a.id} className="rounded bg-slate-950/60 px-2 py-1">
              [{a.ts}] {a.actor} → {a.action} ({a.target || '-'})
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
