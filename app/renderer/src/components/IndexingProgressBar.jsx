import React from 'react';
import { useAppStore } from '../store/useAppStore';
import UIIcon from './UIIcon.jsx';

const IndexingProgressBar = () => {
  const { isIndexing, indexingPipeline } = useAppStore();

  if (!isIndexing) return null;

  return (
    <div className="pointer-events-none">
      <div className="progress-track">
        <div className="progress-fill" />
      </div>
      <div className="progress-label">
        <UIIcon name="layers" size={12} />
        Preparazione artifact · <strong>{indexingPipeline || 'RAG'}</strong>
      </div>
    </div>
  );
};

export default IndexingProgressBar;
