import { useState, useEffect, useCallback } from 'react';
import {
  fetchScenarios,
  fetchScenario,
  createScenario,
  updateScenario,
  deleteScenario,
  fetchSupportItems,
  calculateSupportEffects,
} from '../utils/api';

// ── useScenarios ──────────────────────────────────────────────────────────
export function useScenarios() {
  const [scenarios, setScenarios] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchScenarios();
      setScenarios(data);
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const remove = useCallback(async (id) => {
    await deleteScenario(id);
    setScenarios((prev) => prev.filter((s) => s.scenario_id !== id));
  }, []);

  return { scenarios, loading, error, reload: load, remove };
}

// ── useScenario (single) ─────────────────────────────────────────────────
export function useScenario(scenarioId) {
  const [scenario, setScenario] = useState(null);
  const [loading, setLoading] = useState(!!scenarioId);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!scenarioId) return;
    setLoading(true);
    fetchScenario(scenarioId)
      .then(setScenario)
      .catch((err) => setError(err.response?.data?.detail || err.message))
      .finally(() => setLoading(false));
  }, [scenarioId]);

  const save = useCallback(async (data) => {
    try {
      let result;
      if (scenarioId) {
        result = await updateScenario(scenarioId, data);
      } else {
        result = await createScenario(data);
      }
      setScenario(result);
      return result;
    } catch (err) {
      throw new Error(err.response?.data?.detail || err.message);
    }
  }, [scenarioId]);

  return { scenario, loading, error, save };
}

// ── useSupportItems ──────────────────────────────────────────────────────
export function useSupportItems() {
  const [items, setItems] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchSupportItems()
      .then(setItems)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  const calcEffects = useCallback(async (enabledIds) => {
    if (!enabledIds.length) return {};
    return calculateSupportEffects(enabledIds);
  }, []);

  return { items, loading, calcEffects };
}
