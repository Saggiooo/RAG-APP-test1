import React from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

const MarkdownRenderer = ({ content }) => {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        // 1. Paragrafi
        p: ({ node, ...props }) => <p className="mb-2 leading-relaxed break-words" {...props} />,
        
        // 2. Grassetto (**testo**)
        strong: ({ node, ...props }) => <span className="font-bold text-blue-600 dark:text-blue-400" {...props} />,
        
        // 3. Titoli (# ## ###)
        h1: ({ node, ...props }) => <h1 className="text-xl font-bold mt-4 mb-2 border-b border-gray-300 pb-1" {...props} />,
        h2: ({ node, ...props }) => <h2 className="text-lg font-bold mt-3 mb-2" {...props} />,
        h3: ({ node, ...props }) => <h3 className="text-md font-semibold mt-2 mb-1" {...props} />,

        // 4. Liste (- item)
        ul: ({ node, ...props }) => <ul className="list-disc list-inside mb-2 pl-2 space-y-1" {...props} />,
        ol: ({ node, ...props }) => <ol className="list-decimal list-inside mb-2 pl-2 space-y-1" {...props} />,
        li: ({ node, ...props }) => <li className="text-inherit" {...props} />,

        // 5. Code Blocks (```code```)
        code: ({ node, inline, className, children, ...props }) => {
          return inline ? (
            <code className="bg-gray-200 dark:bg-gray-700 px-1 py-0.5 rounded text-sm font-mono text-red-500 dark:text-red-400" {...props}>
              {children}
            </code>
          ) : (
            <pre className="bg-gray-900 text-gray-100 p-3 rounded-lg overflow-x-auto text-sm font-mono my-2 shadow-inner">
              <code {...props}>{children}</code>
            </pre>
          )
        },

        // 6. Tabelle
        table: ({ node, ...props }) => <div className="overflow-x-auto my-3"><table className="min-w-full divide-y divide-gray-300 border border-gray-300 rounded-lg" {...props} /></div>,
        th: ({ node, ...props }) => <th className="bg-gray-100 dark:bg-gray-700 px-3 py-2 text-left text-xs font-medium uppercase tracking-wider border-b" {...props} />,
        td: ({ node, ...props }) => <td className="px-3 py-2 text-sm border-b border-gray-200 dark:border-gray-700" {...props} />,
        
        // 7. Link
        a: ({ node, ...props }) => <a className="text-blue-500 hover:underline cursor-pointer" target="_blank" rel="noopener noreferrer" {...props} />,
      }}
    >
      {content}
    </ReactMarkdown>
  )
}

export default MarkdownRenderer