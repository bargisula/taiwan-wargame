import axios from 'axios';

const API_BASE = '/api';

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

// ── Scenarios ─────────────────────────────────────────────────────────────
export async function fetchScenarios() {
  const { data } = await api.get('/scenarios');
  return data;
}

export async function fetchScenario(scenarioId) {
  const { data } = await api.get(`/scenarios/${scenarioId}`);
  return data;
}

export async function createScenario(scenario) {
  const { data } = await api.post('/scenarios', scenario);
  return data;
}

export async function updateScenario(scenarioId, updates) {
  const { data } = await api.put(`/scenarios/${scenarioId}`, updates);
  return data;
}

export async function deleteScenario(scenarioId) {
  const { data } = await api.delete(`/scenarios/${scenarioId}`);
  return data;
}

// ── Support Items ─────────────────────────────────────────────────────────
export async function fetchSupportItems() {
  const { data } = await api.get('/support-items');
  return data;
}

export async function calculateSupportEffects(enabledItems) {
  const { data } = await api.post('/support-items/calculate-effects', enabledItems);
  return data;
}

// ── Analysis ──────────────────────────────────────────────────────────────
export async function runStrategyComparison(payload = {}) {
  const { data } = await api.post('/analysis/strategy-comparison', payload);
  return data;
}

export async function runQuickAssess(payload = {}) {
  const { data } = await api.post('/analysis/quick-assess', payload);
  return data;
}

export async function runCapabilityCounterfactual(payload = {}) {
  const { data } = await api.post('/analysis/capability-counterfactual', payload);
  return data;
}

// ── Validation ────────────────────────────────────────────────────────────
export async function validateScenario(scenario) {
  const { data } = await api.post('/scenarios/validate', scenario);
  return data;
}

// ── Import ────────────────────────────────────────────────────────────────
export async function importYamlScenarios() {
  const { data } = await api.post('/scenarios/import-yaml');
  return data;
}

export default api;
