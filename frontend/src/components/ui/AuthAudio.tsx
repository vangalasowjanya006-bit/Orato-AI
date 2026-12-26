import { useEffect, useState } from 'react';
import { api } from '../../lib/api';

interface AuthAudioProps {
  evalId: string;
  style?: React.CSSProperties;
}

export function AuthAudio({ evalId, style }: AuthAudioProps) {
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    let created: string | null = null;
    setError(false);
    setBlobUrl(null);
    api
      .fetchAudioBlobUrl(evalId)
      .then((url) => {
        if (active) {
          created = url;
          setBlobUrl(url);
        } else {
          URL.revokeObjectURL(url);
        }
      })
      .catch(() => {
        if (active) setError(true);
      });
    return () => {
      active = false;
      if (created) URL.revokeObjectURL(created);
    };
  }, [evalId]);

  if (error) {
    return (
      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
        Audio playback unavailable.
      </div>
    );
  }
  if (!blobUrl) return null;
  return <audio controls src={blobUrl} style={{ width: '100%', height: 34, ...style }} />;
}
