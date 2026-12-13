import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  Server,
  ShieldAlert,
  DownloadCloud,
  Wand2,
  Settings,
  Sun,
  Moon,
} from 'lucide-react';
import { api } from './api/client';
import { I18nProvider, useI18n, Locale } from './i18n';
import { LanguageModal } from './components/LanguageModal';
import { DashboardPage } from './pages/DashboardPage';
import { DevicesPage } from './pages/DevicesPage';
import { SecurityPage } from './pages/SecurityPage';
import { UpdatesPage } from './pages/UpdatesPage';
import { SetupWizardPage } from './pages/SetupWizardPage';
import { SettingsPage } from './pages/SettingsPage';

type Tab = 'dashboard' | 'devices' | 'security' | 'updates' | 'wizard' | 'settings';

const Shell: React.FC = () => {
  const { t, locale, setLocale } = useI18n();
  const [tab, setTab] = useState<Tab>('dashboard');
  const [showLangModal, setShowLangModal] = useState(false);
  const [dark, setDark] = useState(true);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  useEffect(() => {
    const stored = localStorage.getItem('netscope_locale') as Locale | null;
    if (stored) {
      setLocale(stored);
    }
    api.setupStatus()
      .then((st) => {
        if (!st.locale && !stored) {
          setShowLangModal(true);
        } else if (st.locale && !stored) {
          setLocale(st.locale);
        }
        if (!st.wizard_completed) {
          setTab('wizard');
        }
      })
      .catch(() => {});
  }, []);

  const handleLanguagePick = async (l: Locale) => {
    setLocale(l);
    setShowLangModal(false);
    await api.setupComplete({ locale: l }).catch(() => {});
  };

  const navItems: { id: Tab; label: string; icon: React.ReactNode }[] = [
    { id: 'dashboard', label: t('nav.dashboard'), icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: 'devices', label: t('nav.devices'), icon: <Server className="h-4 w-4" /> },
    { id: 'security', label: t('nav.security'), icon: <ShieldAlert className="h-4 w-4" /> },
    { id: 'updates', label: t('nav.updates'), icon: <DownloadCloud className="h-4 w-4" /> },
    { id: 'wizard', label: t('nav.wizard'), icon: <Wand2 className="h-4 w-4" /> },
    { id: 'settings', label: t('nav.settings'), icon: <Settings className="h-4 w-4" /> },
  ];

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {showLangModal && <LanguageModal onSelect={handleLanguagePick} />}

      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur dark:border-slate-800 dark:bg-slate-950/90">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-6">
            <span className="text-lg font-bold tracking-tight text-sky-500">NetScope</span>
            <nav className="hidden gap-1 md:flex">
              {navItems.map((n) => (
                <button
                  key={n.id}
                  onClick={() => setTab(n.id)}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
                    tab === n.id
                      ? 'bg-sky-600 text-white'
                      : 'text-slate-600 hover:bg-slate-200 dark:text-slate-300 dark:hover:bg-slate-800'
                  }`}
                >
                  {n.icon} {n.label}
                </button>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setLocale(locale === 'de' ? 'en' : 'de')}
              className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold uppercase dark:border-slate-700"
            >
              {locale}
            </button>
            <button
              onClick={() => setDark(!dark)}
              className="rounded-lg border border-slate-300 p-1.5 dark:border-slate-700"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Mobile / Tablet Navigation Bar */}
        <nav className="flex gap-1 overflow-x-auto border-t border-slate-800 px-2 py-1.5 md:hidden">
          {navItems.map((n) => (
            <button
              key={n.id}
              onClick={() => setTab(n.id)}
              className={`flex shrink-0 items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium ${
                tab === n.id ? 'bg-sky-600 text-white' : 'text-slate-400'
              }`}
            >
              {n.icon} {n.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl p-4 sm:p-6">
        {tab === 'dashboard' && <DashboardPage />}
        {tab === 'devices' && <DevicesPage />}
        {tab === 'security' && <SecurityPage />}
        {tab === 'updates' && <UpdatesPage />}
        {tab === 'wizard' && <SetupWizardPage onDone={() => setTab('dashboard')} />}
        {tab === 'settings' && <SettingsPage />}
      </main>
    </div>
  );
};

export default function App() {
  return (
    <I18nProvider>
      <Shell />
    </I18nProvider>
  );
}
