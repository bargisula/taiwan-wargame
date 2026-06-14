import React from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useScenario } from '../hooks/useScenarios';
import ScenarioBuilder from '../components/ScenarioBuilder';
import { createScenario, updateScenario } from '../utils/api';

export default function ScenarioEditorPage({ basePath = '' }) {
  const { scenarioId } = useParams();
  const navigate = useNavigate();
  const { scenario, loading, error } = useScenario(scenarioId);

  const isNew = !scenarioId;

  const handleSave = async (formData) => {
    if (isNew) {
      await createScenario(formData);
    } else {
      await updateScenario(scenarioId, formData);
    }
    navigate(`${basePath}/scenarios`);
  };

  if (!isNew && loading) {
    return <div className="text-center py-12 text-[var(--color-text-muted)]">載入中...</div>;
  }

  if (!isNew && error) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-6">
        <div className="p-3 bg-red-900/30 border border-red-700 rounded-lg text-red-300 text-sm">
          載入失敗: {error}
        </div>
      </div>
    );
  }

  return (
    <div className="px-4 py-6">
      <ScenarioBuilder
        onSave={handleSave}
        initialScenario={isNew ? undefined : scenario}
        onCancel={() => navigate(`${basePath}/scenarios`)}
      />
    </div>
  );
}
