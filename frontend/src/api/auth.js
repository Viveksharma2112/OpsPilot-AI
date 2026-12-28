async function request(path, options = {}) {
  const response = await fetch(`/api/v1/auth${path}`, {
    ...options, credentials: 'include', headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
  });
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) {
    const detail = Array.isArray(data?.detail)
      ? data.detail.map(item => `${item.field || item.loc?.at(-1) || 'field'}: ${item.message || item.msg}`).join(' ')
      : data?.detail;
    const failure = new Error(detail || 'Authentication request failed');
    failure.validation = Array.isArray(data?.detail) ? data.detail : [];
    throw failure;
  }
  return data;
}
export const currentUser = () => request('/me');
export const login = (username, password, rememberMe = false) => request('/login', { method: 'POST', body: JSON.stringify({ username, password, remember_me: rememberMe }) });
export const register = (payload) => request('/register', { method: 'POST', body: JSON.stringify(payload) });
export const logout = () => request('/logout', { method: 'POST' });
