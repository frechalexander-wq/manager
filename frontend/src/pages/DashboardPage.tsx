import React, { useEffect, useState } from 'react';
import GridLayout, { WidthProvider } from 'react-grid-layout';
import 'react-grid-layout/css/styles.css';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { Edit3, Save, Plus } from 'lucide-react';
import { api } from '../api/client';
import { useI18n } from '../i18n';

const ResponsiveGrid = WidthProvider(GridLayout);

export const DashboardPage: React.FC = () => {
  const { t } = useI18n();
  const [dashboards, setDashboards] = useState<any[]>([]);
  const [activeId, setActiveId] = useState<string>('');
  const [editing, setEditing] = useState(false);
  const [devices, setDevices] = useState<any[]>([]);
  const [throughput, setThroughput] = useState<any[]>([]);
  const [windowRange, setWindowRange] = useState('1h');

  useEffect(() => {
    Promise.all([
      api.listDashboards().catch(() => []),
      api.listDevices().catch(() => []),
    ]).then(([dbs, devs]) => {
      setDashboards(dbs);
      if (dbs.length) setActiveId(dbs[0].id);
      setDevices(devs);
    });
  }, []);

  useEffect(() => {
    api.metricsOverview(windowRange).then((m) => {
      const merged = (m.rx_mbps || []).map((pt: any, idx: number) => ({
        time: new Date(pt.t * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        rx: pt.v,
        tx: m.tx_mbps?.[idx]?.v ?? 0,
      }));
      setThroughput(merged);
    }).catch(() => {});
  }, [windowRange]);

  const active = dashboards.find((d) => d.id === activeId);
  const onlineCount = devices.filter((d) => d.online).length;
  const openFindings = devices.reduce((acc, d) => acc + (d.findings_open || 0), 0);
  const pendingUpdates = devices.reduce((acc, d) => acc + (d.updates?.pending_total || 0), 0);
  const avgRisk = devices.length
    ? Math.round(devices.reduce((acc, d) => acc + (d.risk_score || 0), 0) / devices.length)
    : 0;

  const onLayoutChange = (next: any[]) => {
    if (!active) return;
    const updated = active.layout.map((w: any) => {
      const pos = next.find((p) => p.i === w.i);
      return pos ? { ...w, x: pos.x, y: pos.y, w: pos.w, h: pos.h } : w;
    });
    setDashboards((prev) => prev.map((d) => (d.id === active.id ? { ...d, layout: updated } : d)));
  };

  const saveLayout = async () => {
    if (!active) return;
    await api.saveDashboard(active.id, {
      name: active.name,
      is_default: active.is_default,
      layout: active.layout,
    });
    setEditing(false);
  };

  const addView = async () => {
    const name = prompt(t('dashboard.newView'), 'Security View');
    if (!name) return;
    const created = await api.createDashboard({
      name,
      is_default: false,
      layout: active?.layout || [],
    });
    setDashboards((prev) => [...prev, created]);
    setActiveId(created.id);
  };

  const renderWidget = (w: any) => {
    switch (w.widget) {
      case 'kpi_summary':
        return (
          <div className="grid h-full grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-lg bg-slate-950/60 p-3">
              <div className="text-xs text-slate-400">{t('dashboard.devicesOnline')}</div>
              <div className="mt-1 text-2xl font-bold text-emerald-400">
                {onlineCount} / {devices.length}
              </div>
            </div>
            <div className="rounded-lg bg-slate-950/60 p-3">
              <div className="text-xs text-slate-400">{t('dashboard.openFindings')}</div>
              <div className="mt-1 text-2xl font-bold text-amber-400">{openFindings}</div>
            </div>
            <div className="rounded-lg bg-slate-950/60 p-3">
              <div className="text-xs text-slate-400">{t('dashboard.pendingUpdates')}</div>
              <div className="mt-1 text-2xl font-bold text-sky-400">{pendingUpdates}</div>
            </div>
            <div className="rounded-lg bg-slate-950/60 p-3">
              <div className="text-xs text-slate-400">{t('dashboard.avgRisk')}</div>
              <div className="mt-1 text-2xl font-bold text-rose-400">{avgRisk} / 100</div>
            </div>
          </div>
        );

      case 'throughput_chart':
        return (
          <div className="flex h-full flex-col">
            <div className="mb-2 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-200">{t('dashboard.networkThroughput')}</h3>
              <select
                value={windowRange}
                onChange={(e) => setWindowRange(e.target.value)}
                className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs"
              >
                <option value="15m">15m</option>
                <option value="1h">1h</option>
                <option value="6h">6h</option>
                <option value="24h">24h</option>
              </select>
            </div>
            <div className="flex-1">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={throughput}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="time" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155' }} />
                  <Line type="monotone" dataKey="rx" name="RX Mbit/s" stroke="#38bdf8" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="tx" name="TX Mbit/s" stroke="#34d399" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        );

      case 'risk_overview':
        return (
          <div className="flex h-full flex-col">
            <h3 className="mb-3 text-sm font-semibold text-slate-200">{t('dashboard.riskOverview')}</h3>
            <div className="space-y-2 overflow-y-auto text-xs">
              {devices.slice(0, 6).map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded bg-slate-950/50 px-3 py-2">
                  <span className="truncate font-medium">{d.display_name}</span>
                  <span
                    className={`rounded px-2 py-0.5 font-mono font-bold ${
                      d.risk_score >= 50
                        ? 'bg-rose-500/20 text-rose-400'
                        : d.risk_score >= 20
                        ? 'bg-amber-500/20 text-amber-300'
                        : 'bg-emerald-500/20 text-emerald-400'
                    }`}
                  >
                    {d.risk_score}
                  </span>
                </div>
              ))}
            </div>
          </div>
        );

      case 'update_backlog':
        return (
          <div className="flex h-full flex-col">
            <h3 className="mb-3 text-sm font-semibold text-slate-200">{t('dashboard.updateBacklog')}</h3>
            <div className="space-y-2 overflow-y-auto text-xs">
              {devices
                .filter((d) => (d.updates?.pending_total || 0) > 0)
                .slice(0, 6)
                .map((d) => (
                  <div key={d.id} className="flex items-center justify-between rounded bg-slate-950/50 px-3 py-2">
                    <span>{d.display_name}</span>
                    <span className="rounded bg-sky-500/20 px-2 py-0.5 text-sky-300">
                      {d.updates.pending_total} pkg
                    </span>
                  </div>
                ))}
            </div>
          </div>
        );

      default:
        return (
          <div className="flex h-full flex-col">
            <h3 className="mb-3 text-sm font-semibold text-slate-200">{t('dashboard.recentDevices')}</h3>
            <div className="space-y-1.5 overflow-y-auto text-xs">
              {devices.slice(0, 8).map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded bg-slate-950/50 px-3 py-1.5">
                  <span className="flex items-center gap-2">
                    <span className={`h-2 w-2 rounded-full ${d.online ? 'bg-emerald-400' : 'bg-slate-600'}`} />
                    {d.display_name}
                  </span>
                  <span className="font-mono text-slate-400">{d.ip}</span>
                </div>
              ))}
            </div>
          </div>
        );
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          {dashboards.map((db) => (
            <button
              key={db.id}
              onClick={() => setActiveId(db.id)}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                db.id === activeId ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              {db.name}
            </button>
          ))}
          <button
            onClick={addView}
            className="flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" /> {t('dashboard.newView')}
          </button>
        </div>

        <button
          onClick={editing ? saveLayout : () => setEditing(true)}
          className="flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-sm font-medium text-sky-400 hover:bg-slate-700"
        >
          {editing ? <Save className="h-4 w-4" /> : <Edit3 className="h-4 w-4" />}
          {editing ? t('dashboard.saveLayout') : t('dashboard.editLayout')}
        </button>
      </div>

      {active && (
        <ResponsiveGrid
          className="layout"
          layout={active.layout}
          cols={12}
          rowHeight={68}
          isDraggable={editing}
          isResizable={editing}
          onLayoutChange={onLayoutChange}
        >
          {active.layout.map((w: any) => (
            <div
              key={w.i}
              className={`rounded-xl border bg-slate-900/90 p-4 shadow ${
                editing ? 'cursor-move border-sky-500/60' : 'border-slate-800'
              }`}
            >
              {renderWidget(w)}
            </div>
          ))}
        </ResponsiveGrid>
      )}
    </div>
  );
};
