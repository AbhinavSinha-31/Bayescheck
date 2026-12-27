import { createContext, use, useState, type ReactNode } from "react";

import { DEFAULT_PREFERENCES, preferencesSchema, type Preferences } from "@/types/preferences";

const STORAGE_KEY = "bayescheck.preferences";

function load(): Preferences {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null");
    return preferencesSchema.catch(DEFAULT_PREFERENCES).parse(stored);
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

interface PreferencesValue {
  preferences: Preferences;
  /** Returns false if the browser refused to store them, so they last only for this visit. */
  save: (next: Preferences) => boolean;
}

const PreferencesContext = createContext<PreferencesValue | null>(null);

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [preferences, setPreferences] = useState(load);

  const save = (next: Preferences) => {
    setPreferences(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      return true;
    } catch {
      return false;
    }
  };

  return <PreferencesContext value={{ preferences, save }}>{children}</PreferencesContext>;
}

export function usePreferences(): PreferencesValue {
  const value = use(PreferencesContext);
  if (!value) throw new Error("usePreferences must be used inside PreferencesProvider");
  return value;
}
