import React from 'react';
import { useAppStore } from '../store/useAppStore'; // ⬅️ AGGIUNGI LE GRAFFE { }

const IndexingProgressBar = () => {
  const { isIndexing, indexingProvider } = useAppStore();

  if (!isIndexing) return null;

  return (
    <div className="fixed top-0 left-0 w-full z-50 flex flex-col pointer-events-none">
      <div className="h-1 w-full bg-gray-200 dark:bg-gray-800 overflow-hidden">
        <div className="h-full bg-gradient-to-r from-blue-500 via-indigo-500 to-purple-500 animate-progress-indeterminate origin-left"></div>
      </div>
      
      <div className="mx-auto mt-2 px-4 py-1 bg-blue-600 text-white text-xs rounded-full shadow-lg opacity-90 animate-bounce">
        Indicizzazione in corso con <strong>{indexingProvider || 'RAG'}</strong>...
      </div>
    </div>
  );
};

export default IndexingProgressBar;