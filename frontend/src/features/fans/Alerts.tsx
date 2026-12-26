import { useState, useEffect } from 'react';
import { request, root } from '../match/live';
export function Alerts({ token }: { token: string }) {
  const [key, configure] = useState('');
  const [busy, loading] = useState(false);
  const [enabled, update] = useState(false);
  const [error, show] = useState('');
  useEffect(() => {
    if (!('PushManager' in window && 'Notification' in window && 'serviceWorker' in navigator))
      return;
    void request<{ publicKey: string | null }>(root + '/push')
      .then(async (cfg) => {
        if (!cfg.publicKey) return;
        const r = await navigator.serviceWorker.ready;
        update(!!(await r.pushManager.getSubscription()));
        configure(cfg.publicKey);
      })
      .catch(() => show('Could not check alert settings.'));
  }, []);
  async function toggle() {
    loading(true);
    show('');
    try {
      if (!enabled && (await Notification.requestPermission()) !== 'granted') {
        show('Notifications blocked. Allow them in your browser settings.');
        return;
      }
      const worker = await navigator.serviceWorker.ready;
      if (enabled) {
        const sub = await worker.pushManager.getSubscription();
        if (sub) {
          await request(root + '/push/unsubscribe', token, { endpoint: sub.endpoint });
          await sub.unsubscribe();
        }
        update(false);
      } else {
        const sub = await worker.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: key,
        });
        try {
          await request(root + '/push', token, { endpoint: sub.endpoint, ...sub.toJSON().keys });
          update(true);
        } catch (e) {
          await sub.unsubscribe();
          throw e;
        }
      }
    } catch {
      show('Could not update this device. Please retry.');
    } finally {
      loading(false);
    }
  }
  return (
    <div>
      <p>Wicket alerts for this device</p>
      {key ? (
        <button disabled={busy} onClick={() => void toggle()}>
          {enabled ? 'Unsubscribe' : 'Enable alerts'}
        </button>
      ) : (
        <small>Background alerts unavailable.</small>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
