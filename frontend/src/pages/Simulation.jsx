import React from 'react';
import SimulationControl from '../components/SimulationControl';

export default function SimulationPage() {
  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <h2 className="text-lg font-bold mb-4">戰鬥模擬</h2>
      <SimulationControl />
    </div>
  );
}
