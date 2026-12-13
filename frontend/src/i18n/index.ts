import React, { createContext, useContext, useState } from 'react';
import en from './en.json';
import de from './de.json';

export type Locale = 'de' | 'en';
const DICTS: Record<Locale, any> = { en, de };

interface I18nCtx {
  locale: Locale;
  setLocale: (l: Locale) => void;
  t: (path: string) => string;
}

const Context = createContext<I18nCtx>({
  locale: 'de',
  setLocale: () => {},
  t: (p) => p,
});

export const I18nProvider: React.FC<{ initial?: Locale; children: React.ReactNode }> = ({
  initial = 'de',
  children,
}) => {
  const [locale, setLocaleState] = useState<Locale>(initial);

  const setLocale = (l: Locale) => {
    setLocaleState(l);
    localStorage.setItem('netscope_locale', l);
  };

  const t = (path: string): string => {
    const parts = path.split('.');
    let cur = DICTS[locale];
    for (const part of parts) {
      cur = cur?.[part];
    }
    return typeof cur === 'string' ? cur : path;
  };

  return React.createElement(Context.Provider, { value: { locale, setLocale, t } }, children);
};

export const useI18n = () => useContext(Context);
