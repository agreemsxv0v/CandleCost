// The API runs on the same machine as the frontend, on port 8000. Using the page's own hostname means
// it also works when you open the app from a phone at http://<your-pc-ip>:5173.
// In a built (hosted) copy the API serves the site itself, so it is on the same address.
const defaultApi = import.meta.env.PROD ? `${location.origin}/api/v1` : `${location.protocol}//${location.hostname}:8000/api/v1`

export const config = {
  appName: import.meta.env.VITE_APP_NAME ?? 'CandleCost',
  apiUrl: import.meta.env.VITE_API_URL || defaultApi,
  // true = every page uses the sample data in src/mock and login is a local demo (see auth.tsx)
  useMock: (import.meta.env.VITE_USE_MOCK ?? 'false') === 'true',
}
