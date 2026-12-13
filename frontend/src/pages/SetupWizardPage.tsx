import React, { useState } from 'react';
import { CheckCircle, ChevronRight, ChevronLeft } from 'lucide-react';
import { api } from '../api/client';
import { useI18n, Locale } from '../i18n';

const STEPS = [
  'Language & Timezone',
  'Networks & VLANs',
  'Router & Switch (Omada / SNMP)',
  'Virtualization (Proxmox)',
  'Identity (Keycloak / FreeIPA)',
  'Remote Access (SSH / VNC / Guacamole)',
  'Execution Backend (Ansible SSH)',
  'Vulnerability Scanner (Greenbone / NVD)',
];

export const SetupWizardPage: React.FC<{ onDone: () => void }> = ({ onDone }) => {
  const { t, locale, setLocale } = useI18n();
  const [step, setStep] = useState(0);
  const [cidr, setCidr] = useState('192.168.1.0/24');
  const [netName, setNetName] = useState('Main LAN');
  const [vlanId, setVlanId] = useState('');
  const [testMsg, setTestMsg] = useState('');

  // Generic state for integration steps
  const [omadaUrl, setOmadaUrl] = useState('https://omada.malex.fun:8043');
  const [omadaUser, setOmadaUser] = useState('netscope-viewer');
  const [omadaPass, setOmadaPass] = useState('');
  const [pveHost, setPveHost] = useState('');
  const [pveTokenId, setPveTokenId] = useState('netscope@pve!netscope');
  const [pveTokenVal, setPveTokenVal] = useState('');
  const [ipaServer, setIpaServer] = useState('ldaps://dc01.malex.fun');
  const [ipaBindDn, setIpaBindDn] = useState('uid=netscope,cn=users,cn=accounts,dc=malex,dc=fun');
  const [ipaBindPw, setIpaBindPw] = useState('');
  const [guacUrl, setGuacUrl] = useState('https://guac.malex.fun');
  const [guacUser, setGuacUser] = useState('guacadmin');
  const [guacPass, setGuacPass] = useState('');
  const [ansHost, setAnsHost] = useState('');
  const [ansUser, setAnsUser] = useState('ansible');
  const [ansKey, setAnsKey] = useState('');
  const [vulnType, setVulnType] = useState<'greenbone' | 'nmap_nvd'>('greenbone');
  const [gvmPass, setGvmPass] = useState('');

  const saveStep = async () => {
    setTestMsg('');
    if (step === 0) {
      await api.setupComplete({ locale, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone });
    } else if (step === 1 && cidr) {
      await api.addNetwork({ name: netName, cidr, vlan_id: vlanId ? Number(vlanId) : null });
    } else if (step === 2 && omadaPass) {
      await api.saveIntegration({
        category: 'router',
        name: 'omada',
        enabled: true,
        config: { base_url: omadaUrl, site: 'Default', verify_tls: false },
        secrets: { username: omadaUser, password: omadaPass },
      });
    } else if (step === 3 && pveHost) {
      await api.saveIntegration({
        category: 'virt',
        name: 'proxmox',
        enabled: true,
        config: { host: pveHost, port: 8006, verify_tls: false },
        secrets: { token_name: pveTokenId, token_value: pveTokenVal },
      });
    } else if (step === 4 && ipaBindPw) {
      await api.saveIntegration({
        category: 'identity',
        name: 'freeipa',
        enabled: true,
        config: { server: ipaServer, base_dn: 'dc=malex,dc=fun', verify_tls: false },
        secrets: { bind_dn: ipaBindDn, bind_pw: ipaBindPw },
      });
    } else if (step === 5 && guacPass) {
      await api.saveIntegration({
        category: 'remote',
        name: 'guacamole',
        enabled: true,
        config: { base_url: guacUrl, data_source: 'postgresql', verify_tls: true },
        secrets: { username: guacUser, password: guacPass },
      });
    } else if (step === 6 && ansHost) {
      await api.saveIntegration({
        category: 'exec',
        name: 'ansible_ssh',
        enabled: true,
        config: { host: ansHost, user: ansUser, remote_dir: '/opt/netscope', inventory_path: '/opt/netscope/inventory.yml' },
        secrets: { private_key: ansKey },
      });
    } else if (step === 7) {
      await api.saveIntegration({
        category: 'vuln',
        name: vulnType,
        enabled: true,
        config: vulnType === 'greenbone' ? { socket: '/run/gvmd/gvmd.sock' } : { cache_days: 7 },
        secrets: vulnType === 'greenbone' ? { username: 'admin', password: gvmPass } : {},
      });
      await api.setupComplete({ wizard_completed: true });
      onDone();
      return;
    }
    setStep((s) => Math.min(STEPS.length - 1, s + 1));
  };

  return (
    <div className="mx-auto max-w-2xl rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-xl">
      <div className="mb-6">
        <div className="text-xs font-semibold uppercase text-sky-400">
          {t('wizard.step')} {step + 1} {t('wizard.of')} {STEPS.length}
        </div>
        <h2 className="mt-1 text-xl font-bold text-white">{STEPS[step]}</h2>
        <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
          <div
            className="h-full bg-sky-500 transition-all"
            style={{ width: `${((step + 1) / STEPS.length) * 100}%` }}
          />
        </div>
      </div>

      <div className="space-y-4">
        {step === 0 && (
          <div className="grid grid-cols-2 gap-3">
            {(['de', 'en'] as Locale[]).map((l) => (
              <button
                key={l}
                onClick={() => setLocale(l)}
                className={`rounded-xl border p-4 font-semibold ${
                  locale === l ? 'border-sky-500 bg-sky-500/10 text-white' : 'border-slate-700 text-slate-300'
                }`}
              >
                {l === 'de' ? 'Deutsch' : 'English'}
              </button>
            ))}
          </div>
        )}

        {step === 1 && (
          <div className="space-y-3">
            <input value={netName} onChange={(e) => setNetName(e.target.value)} placeholder="Name" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input value={cidr} onChange={(e) => setCidr(e.target.value)} placeholder="192.168.1.0/24" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono" />
            <input value={vlanId} onChange={(e) => setVlanId(e.target.value)} placeholder="VLAN ID (optional)" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
          </div>
        )}

        {step === 2 && (
          <div className="space-y-3">
            <input value={omadaUrl} onChange={(e) => setOmadaUrl(e.target.value)} placeholder="Omada Controller URL" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input value={omadaUser} onChange={(e) => setOmadaUser(e.target.value)} placeholder="Local Viewer User" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input type="password" value={omadaPass} onChange={(e) => setOmadaPass(e.target.value)} placeholder="Password" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
          </div>
        )}

        {step === 3 && (
          <div className="space-y-3">
            <input value={pveHost} onChange={(e) => setPveHost(e.target.value)} placeholder="Proxmox Host / IP" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input value={pveTokenId} onChange={(e) => setPveTokenId(e.target.value)} placeholder="netscope@pve!netscope" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input type="password" value={pveTokenVal} onChange={(e) => setPveTokenVal(e.target.value)} placeholder="API Token Secret" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
          </div>
        )}

        {step === 4 && (
          <div className="space-y-3">
            <input value={ipaServer} onChange={(e) => setIpaServer(e.target.value)} placeholder="ldaps://dc01.malex.fun" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input value={ipaBindDn} onChange={(e) => setIpaBindDn(e.target.value)} placeholder="Bind DN" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input type="password" value={ipaBindPw} onChange={(e) => setIpaBindPw(e.target.value)} placeholder="Bind Password" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
          </div>
        )}

        {step === 5 && (
          <div className="space-y-3">
            <p className="text-xs text-slate-400">SSH (xterm.js) & VNC (noVNC) are built-in. Optional: link Guacamole for RDP.</p>
            <input value={guacUrl} onChange={(e) => setGuacUrl(e.target.value)} placeholder="Guacamole URL" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input value={guacUser} onChange={(e) => setGuacUser(e.target.value)} placeholder="Guacamole User" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input type="password" value={guacPass} onChange={(e) => setGuacPass(e.target.value)} placeholder="Guacamole Password" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
          </div>
        )}

        {step === 6 && (
          <div className="space-y-3">
            <input value={ansHost} onChange={(e) => setAnsHost(e.target.value)} placeholder="Ansible LXC IP / Host" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <input value={ansUser} onChange={(e) => setAnsUser(e.target.value)} placeholder="SSH User" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            <textarea rows={4} value={ansKey} onChange={(e) => setAnsKey(e.target.value)} placeholder="SSH Private Key (PEM)" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs" />
          </div>
        )}

        {step === 7 && (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={() => setVulnType('greenbone')}
                className={`rounded-lg border p-3 text-sm ${vulnType === 'greenbone' ? 'border-sky-500 bg-sky-500/10' : 'border-slate-700'}`}
              >
                Greenbone / OpenVAS (Full)
              </button>
              <button
                onClick={() => setVulnType('nmap_nvd')}
                className={`rounded-lg border p-3 text-sm ${vulnType === 'nmap_nvd' ? 'border-sky-500 bg-sky-500/10' : 'border-slate-700'}`}
              >
                Nmap + NVD (Lite)
              </button>
            </div>
            {vulnType === 'greenbone' && (
              <input type="password" value={gvmPass} onChange={(e) => setGvmPass(e.target.value)} placeholder="GMP Admin Password" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
            )}
          </div>
        )}

        {testMsg && <div className="text-xs text-emerald-400">{testMsg}</div>}
      </div>

      <div className="mt-8 flex items-center justify-between">
        <button
          disabled={step === 0}
          onClick={() => setStep((s) => Math.max(0, s - 1))}
          className="flex items-center gap-1 rounded-lg border border-slate-700 px-3 py-2 text-sm disabled:opacity-40"
        >
          <ChevronLeft className="h-4 w-4" /> {t('wizard.back')}
        </button>

        <div className="flex gap-2">
          <button
            onClick={() => (step === STEPS.length - 1 ? onDone() : setStep((s) => s + 1))}
            className="rounded-lg px-3 py-2 text-sm text-slate-400 hover:text-white"
          >
            {t('wizard.skip')}
          </button>
          <button
            onClick={saveStep}
            className="flex items-center gap-1.5 rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-500"
          >
            {step === STEPS.length - 1 ? (
              <>
                <CheckCircle className="h-4 w-4" /> {t('wizard.finish')}
              </>
            ) : (
              <>
                {t('wizard.next')} <ChevronRight className="h-4 w-4" />
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
