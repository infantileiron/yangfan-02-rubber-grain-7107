import { request } from './client.js';

export const api = {
  signIn: data => request('/auth/login', { method: 'POST', body: data }),
  profile: () => request('/profile'),
  datasets: () => request('/datasets'),
  dataset: id => request('/datasets/' + id),
  upload: data => request('/datasets', { method: 'POST', body: data }),
  runs: () => request('/runs'),
  run: id => request('/runs/' + id),
  submit: data => request('/runs', { method: 'POST', body: data }),
  review: (id, data) => request('/runs/' + id + '/review', { method: 'POST', body: data }),
  reviews: () => request('/reviews'),
  plan: id => request('/runs/' + id + '/plan'),
  createPlan: (id, data) => request('/runs/' + id + '/plan', { method: 'POST', body: data }),
  confirm: (id, data) => request('/plans/' + id + '/confirm', { method: 'POST', body: data }),
  saveStock: data => request('/stock', { method: 'PUT', body: data }),
  audit: () => request('/audit'),
  download: path => request(path, { download: true }),
};
