// Keep local Vite and Caddy same-origin. Hosted clients use one HTTPS API for both transports.
export function endpoints(base: string) {
  const origin = base === '/api' ? '' : new URL(base).origin;
  if (origin && (!origin.startsWith('https://') || base !== origin + '/api')) {
    throw new Error('Expected VITE_API_BASE=/api or https://your-api-host/api');
  }
  return {
    http: (path: string) => origin + path,
    socket(head: number) {
      const url = new URL('/ws?matchId=demo&since=' + head, origin || location.href);
      url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
      return url;
    },
  };
}

export const api = endpoints(import.meta.env.VITE_API_BASE ?? '/api');
