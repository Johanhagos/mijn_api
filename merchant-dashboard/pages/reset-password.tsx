import { useState } from 'react';
import { useRouter } from 'next/router';
import { API_BASE } from '../lib/config';

export default function ResetPassword() {
  const router = useRouter();
  const token = typeof router.query.token === 'string' ? router.query.token : '';
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError('');
    setMessage('');

    if (!token) {
      setError('This reset link is invalid or expired. Request a new one.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    if (new TextEncoder().encode(password).length > 72) {
      setError('Password must be no more than 72 UTF-8 bytes.');
      return;
    }

    setLoading(true);
    try {
      const response = await fetch(`${API_BASE}/reset_password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, new_password: password }),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(body.detail || 'Could not reset password.');

      setMessage(body.message || 'Password reset. You can now sign in.');
      setPassword('');
      setConfirmPassword('');
    } catch (requestError: any) {
      setError(requestError.message || 'Could not reset password.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex items-center justify-center min-h-screen bg-gray-50 px-4">
      <form onSubmit={handleSubmit} className="bg-white p-8 rounded shadow-md w-full max-w-md flex flex-col gap-4">
        <h1 className="text-2xl font-bold text-green-700">Choose a new password</h1>
        <p className="text-gray-600">Reset links expire after 30 minutes and can only be used once.</p>
        {error && <p className="text-red-600" role="alert">{error}</p>}
        {message && <p className="text-green-700" role="status">{message}</p>}
        {!message && (
          <>
            <input
              type="password"
              placeholder="New password"
              autoComplete="new-password"
              minLength={6}
              maxLength={72}
              value={password}
              onChange={event => setPassword(event.target.value)}
              className="border p-2 rounded"
              required
            />
            <input
              type="password"
              placeholder="Confirm new password"
              autoComplete="new-password"
              minLength={6}
              maxLength={72}
              value={confirmPassword}
              onChange={event => setConfirmPassword(event.target.value)}
              className="border p-2 rounded"
              required
            />
            <button disabled={loading} className="bg-green-600 text-white p-2 rounded disabled:opacity-50">
              {loading ? 'Updating…' : 'Set new password'}
            </button>
          </>
        )}
        <a href="/login" className="text-center text-blue-600 hover:underline">Back to login</a>
      </form>
    </div>
  );
}
