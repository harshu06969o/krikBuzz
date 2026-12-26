import { useEffect, useRef, useState } from 'react';
import { Mic, Volume2 } from 'lucide-react';
interface Recognition {
  lang: string;
  start(): void;
  stop(): void;
  abort(): void;
  onend: () => void;
  onerror: () => void;
  onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
}
type VoiceWindow = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
export function Voice({
  edit,
  answer,
  online,
}: {
  edit: (q: string) => void;
  answer: string;
  online: boolean;
}) {
  const w = window as VoiceWindow;
  const Engine = w.SpeechRecognition ?? w.webkitSpeechRecognition;
  const active = useRef<Recognition | null>(null);
  const [listening, set] = useState(false);
  const [hint, show] = useState('');
  const [speaking, speak] = useState(false);
  useEffect(
    () => () => {
      active.current?.abort();
      window.speechSynthesis?.cancel();
    },
    [],
  );
  function start() {
    if (!Engine) return;
    const rec = (active.current = new Engine());
    rec.lang = 'en-IN';
    const done = () => {
      if (active.current === rec) {
        active.current = null;
        set(false);
      }
    };
    rec.onresult = (e) => {
      if (active.current === rec) edit((e.results[0]?.[0]?.transcript ?? '').slice(0, 180));
    };
    rec.onend = done;
    rec.onerror = () => {
      if (active.current === rec) show('Microphone unavailable. Type your question.');
      done();
    };
    try {
      show('');
      rec.start();
      set(true);
      setTimeout(() => {
        if (active.current === rec) {
          done();
          rec.abort();
          show('Timed out. Try typing.');
        }
      }, 12000);
    } catch {
      done();
      show('Voice input unavailable.');
    }
  }
  return (
    <div>
      <small>
        {Engine
          ? 'Your browser may send audio to its speech service. Review the transcript before submitting.'
          : 'Voice input unavailable here. Type your question.'}
      </small>
      <div className="suggest">
        {Engine &&
          (listening ? (
            <>
              <button onClick={() => active.current?.stop()}>Listening · Stop</button>
              <button
                onClick={() => {
                  const r = active.current;
                  active.current = null;
                  r?.abort();
                  set(false);
                }}
              >
                Cancel
              </button>
            </>
          ) : (
            <button disabled={!online} onClick={start}>
              <Mic /> Dictate
            </button>
          ))}
        {answer && window.speechSynthesis && (
          <button
            onClick={() => {
              if (speaking) {
                speechSynthesis.cancel();
                speak(false);
                return;
              }
              const line = new SpeechSynthesisUtterance(answer);
              line.onend = line.onerror = () => speak(false);
              speak(true);
              speechSynthesis.speak(line);
            }}
          >
            <Volume2 />
            {speaking ? 'Stop reading' : 'Read aloud'}
          </button>
        )}
      </div>
      <small>{hint}</small>
    </div>
  );
}
