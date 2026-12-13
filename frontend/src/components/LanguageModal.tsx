import React from 'react';
import { Globe } from 'lucide-react';
import { Locale } from '../i18n';

interface Props {
  onSelect: (locale: Locale) => void;
}

export const LanguageModal: React.FC<Props> = ({ onSelect }) => (
  <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/90 p-4">
    <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-8 text-center shadow-2xl">
      <Globe className="mx-auto mb-4 h-12 w-12 text-sky-400" />
      <h1 className="text-2xl font-bold text-white">NetScope</h1>
      <p className="mt-2 text-sm text-slate-400">
        Sprache auswählen / Choose your language
      </p>
      <div className="mt-6 grid grid-cols-2 gap-4">
        <button
          onClick={() => onSelect('de')}
          className="rounded-xl border border-slate-700 bg-slate-800 px-4 py-4 font-semibold text-white transition hover:border-sky-500 hover:bg-sky-500/10"
        >
          Deutsch (DE)
        </button>
        <button
          onClick={() => onSelect('en')}
          className="rounded-xl border border-slate-700 bg-slate-800 px-4 py-4 font-semibold text-white transition hover:border-sky-500 hover:bg-sky-500/10"
        >
          English (EN)
        </button>
      </div>
    </div>
  </div>
);
