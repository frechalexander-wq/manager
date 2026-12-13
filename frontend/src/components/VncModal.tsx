import React from 'react';
import { X } from 'lucide-react';
import { wsUrl } from '../api/client';

interface Props {
  device: { id: string; display_name: string; ip: string };
  onClose: () => void;
}

export const VncModal: React.FC<Props> = ({ device, onClose }) => {
  const endpoint = wsUrl(`/remote/ws/vnc/${device.id}`);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4">
      <div className="flex h-[80vh] w-full max-w-5xl flex-col overflow-hidden rounded-xl border border-slate-700 bg-slate-950">
        <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2.5">
          <span className="font-mono text-sm text-emerald-400">
            VNC — {device.display_name} ({device.ip})
          </span>
          <button onClick={onClose} className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex flex-1 flex-col items-center justify-center gap-3 p-6 text-center text-sm text-slate-300">
          <p>WebSocket VNC proxy ready on:</p>
          <code className="rounded bg-slate-900 px-3 py-1.5 text-xs text-sky-300">{endpoint}</code>
          <p className="max-w-md text-xs text-slate-400">
            Connect via embedded noVNC RFB canvas or external VNC WebSocket client.
          </p>
        </div>
      </div>
    </div>
  );
};
