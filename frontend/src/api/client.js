import axios from "axios";

const TOKEN_KEY = "trustblock_token";

export const getApiBase = () =>
  process.env.REACT_APP_API_BASE_URL || "http://localhost:8000/api/v1";

export const getToken = () => localStorage.getItem(TOKEN_KEY);

export const setToken = (token) => {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
};

const api = axios.create({
  baseURL: getApiBase(),
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const t = getToken();
  if (t) {
    config.headers.Authorization = `Bearer ${t}`;
  }
  return config;
});

/**
 * OAuth2 password flow: username = email.
 */
export async function login(email, password) {
  const body = new URLSearchParams();
  body.append("username", email);
  body.append("password", password);
  const { data } = await axios.post(`${getApiBase()}/users/login`, body, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  if (data?.access_token) setToken(data.access_token);
  return data;
}

export function logout() {
  setToken(null);
}

/**
 * Issue credential (requires issuer JWT).
 */
export async function issueCredential(payload) {
  const { data } = await api.post("/credentials", payload);
  return data;
}

/**
 * On-chain verification by id (no JWT).
 */
export async function verifyCredentialById(id) {
  const { data } = await axios.get(`${getApiBase()}/credentials/${id}`, {
    headers: { "Content-Type": "application/json" },
  });
  return data;
}

export default api;
