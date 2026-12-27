// Keep local Vite and Caddy same-origin. Hosted clients use one HTTPS API for both transports.
export function endpoints(value: string) {
  const base = value.trim().replace(/\/$/, '');
  const origin = base === '/api' ? '' : base.replace(/\/api$/, '');
  if (base !== '/api' && (!origin.startsWith('https://') || new URL(origin).origin !== origin))
    throw new Error('Expected /api or an HTTPS backend origin');
  return {
    http: (path: string) => origin + path,
    socket(head: number) {
      const url = new URL('/ws?matchId=demo&since=' + head, origin || location.href);
      url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
      return url;
    },
  };
}

function configuredApi() {
  try {
    return { ...endpoints(import.meta.env.VITE_API_BASE ?? '/api'), configured: true };
  } catch {
    return { ...endpoints('/api'), configured: false };
  }
}

export const api = configuredApi();
