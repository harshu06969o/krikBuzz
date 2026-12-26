import { useQuery } from '@tanstack/react-query';
import { Radio, RefreshCw, WifiOff, LoaderCircle, CircleCheck } from 'lucide-react';
import { checkReady } from '../../services/http';
import { Fans } from '../fans/Fans';
import styles from './Connection.module.css';

export function Connection() {
  const { data, isError, isPending, fetchStatus, isFetching, refetch } = useQuery({
    queryKey: ['ready'],
    queryFn: checkReady,
    retry: false,
    refetchInterval: 15000,
  });
  const failed = fetchStatus === 'paused' || isError;
  const Icon = failed ? WifiOff : isPending ? LoaderCircle : CircleCheck;
  return (
    <>
      <div className={styles.label}>
        <Radio aria-hidden="true" />
        Match centre
      </div>
      {data?.simulatorAgeMs != null && !failed ? (
        <>
          <h1>Connected</h1>
          <Fans />
        </>
      ) : (
        <section className={styles.field}>
          <div className={styles.info} role="status" aria-live="polite">
            <Icon
              className={failed ? styles.failed : isPending ? styles.spin : styles.ok}
              size={36}
              aria-hidden="true"
            />
            <h1>{failed ? 'Connection lost' : isPending ? 'Connecting…' : 'Connected'}</h1>
            <p>
              {failed
                ? 'Can’t reach the match service. Check your connection and try again.'
                : isPending
                  ? 'Checking the match service.'
                  : 'The match service is ready.'}
            </p>
          </div>
          <button disabled={isFetching} onClick={() => void refetch()}>
            <RefreshCw
              size={18}
              aria-hidden="true"
              className={isFetching ? styles.spin : undefined}
            />
            {isFetching ? 'Checking…' : failed ? 'Try again' : 'Check connection'}
          </button>
        </section>
      )}
    </>
  );
}
