import { useState } from "react";
import { devLogin, googleLoginUrl, type MeResponse } from "../api";

interface Props {
  me: MeResponse | null;
  onClose: () => void;
  onLoggedIn: () => void; // re-fetch /api/me and resume the pending action
}

/**
 * Sign-in modal (S176). Shown when an anonymous user tries to proceed past the
 * birth form. Offers Google OIDC (real) and, in dev, a stub login. Honest
 * "coming soon" when neither is configured -- never a fake form.
 */
export default function LoginGate({ me, onClose, onLoggedIn }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const google = me?.google_enabled;
  const dev = me?.dev_login_enabled;

  const doDev = async () => {
    setBusy(true);
    setError(null);
    try {
      await devLogin();
      onLoggedIn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Login failed.");
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Sign in">
      <div className="modal">
        <button className="modal-close" aria-label="Close" onClick={onClose}>
          ×
        </button>
        <h2>Sign in to see your reading</h2>
        <p className="sub">
          New here? You get <strong>10 free credits</strong> — enough for around
          a hundred questions — the moment you sign in.
        </p>

        {google && (
          <a className="btn btn-google" href={googleLoginUrl()}>
            Continue with Google
          </a>
        )}

        {dev && (
          <button className="btn btn-dev" onClick={doDev} disabled={busy}>
            {busy ? "Signing in…" : "Dev login (local only)"}
          </button>
        )}

        {!google && !dev && (
          <p className="notice">
            Google sign-in is being set up — please check back soon.
          </p>
        )}

        {error && <p className="error">{error}</p>}
        <p className="fine">
          We use Google only to recognise you on return. We never see your
          password, and we don’t store your email.
        </p>
      </div>
    </div>
  );
}
