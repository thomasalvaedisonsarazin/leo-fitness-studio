import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios';

import type { Tokens } from '../types';

const ACCESS = 'leo.access';
const REFRESH = 'leo.refresh';
const KIOSK = 'leo.kioskToken';

export const tokens = {
  get access(): string | null {
    return localStorage.getItem(ACCESS);
  },
  get refresh(): string | null {
    return localStorage.getItem(REFRESH);
  },
  set(t: Tokens): void {
    localStorage.setItem(ACCESS, t.access_token);
    localStorage.setItem(REFRESH, t.refresh_token);
  },
  clear(): void {
    localStorage.removeItem(ACCESS);
    localStorage.removeItem(REFRESH);
  },
};

export const kioskToken = {
  get: (): string | null => localStorage.getItem(KIOSK),
  set: (t: string): void => localStorage.setItem(KIOSK, t),
  clear: (): void => localStorage.removeItem(KIOSK),
};

/** Same origin: FastAPI serves both the app and the API, so no URL config is needed. */
export const api = axios.create({ baseURL: '/' });

api.interceptors.request.use((config) => {
  const t = tokens.access;
  if (t) config.headers.Authorization = `Bearer ${t}`;
  return config;
});

let refreshing: Promise<string | null> | null = null;

async function refreshAccess(): Promise<string | null> {
  const rt = tokens.refresh;
  if (!rt) return null;
  try {
    const { data } = await axios.post<Tokens>('/auth/refresh', { refresh_token: rt });
    tokens.set(data);
    return data.access_token;
  } catch {
    tokens.clear();
    return null;
  }
}

type RetryConfig = InternalAxiosRequestConfig & { _retry?: boolean };

api.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    const cfg = error.config as RetryConfig | undefined;
    if (error.response?.status === 401 && cfg && !cfg._retry && !cfg.url?.startsWith('/auth/')) {
      cfg._retry = true;
      refreshing ??= refreshAccess().finally(() => {
        refreshing = null;
      });
      const fresh = await refreshing;
      if (fresh) {
        cfg.headers.Authorization = `Bearer ${fresh}`;
        return api(cfg);
      }
      window.dispatchEvent(new Event('leo:logged-out'));
    }
    return Promise.reject(error);
  },
);

/** Kiosk calls use the device token, never the staff session. */
export const kioskApi = axios.create({ baseURL: '/' });
kioskApi.interceptors.request.use((config) => {
  const t = kioskToken.get();
  if (t) config.headers['X-Kiosk-Token'] = t;
  return config;
});

/** Turn any API error into one sentence a front-desk person can act on. */
export function errorMessage(err: unknown, fallback = 'Something went wrong. Please try again.'): string {
  if (axios.isAxiosError(err)) {
    if (!err.response) return 'The Leo app on this laptop is not responding. Is start-leo running?';
    const detail = (err.response.data as { detail?: unknown } | undefined)?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { loc?: unknown[]; msg?: string };
      const field = first.loc?.[first.loc.length - 1];
      return `${typeof field === 'string' ? `${field.replaceAll('_', ' ')}: ` : ''}${first.msg ?? 'invalid value'}`;
    }
  }
  return fallback;
}
