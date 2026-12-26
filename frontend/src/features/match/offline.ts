import type { Snap } from './live';
type Saved = { snap: Snap; saved: number };
let opening: Promise<IDBDatabase> | undefined;
function database() {
  return (opening ??= new Promise<IDBDatabase>((resolve, reject) => {
    const req = indexedDB.open('krikbuzz-public', 1);
    req.onupgradeneeded = () => req.result.createObjectStore('scores');
    req.onerror = () => reject(req.error);
    req.onsuccess = () => resolve(req.result);
  }));
}
export async function restore() {
  const db = await database();
  return new Promise<Saved | undefined>((resolve, reject) => {
    const req = db.transaction('scores').objectStore('scores').get('demo');
    req.onsuccess = () =>
      resolve(
        req.result?.snap?.gameId && Number.isSafeInteger(req.result.snap.lastSeq)
          ? req.result
          : undefined,
      );
    req.onerror = () => reject(req.error);
  });
}
export async function save(snap: Snap) {
  const db = await database();
  const store = db.transaction('scores', 'readwrite').objectStore('scores');
  const req = store.get('demo');
  req.onsuccess = () => {
    if (!req.result || req.result.snap.lastSeq <= snap.lastSeq)
      store.put({ snap, saved: Date.now() }, 'demo');
  };
}
