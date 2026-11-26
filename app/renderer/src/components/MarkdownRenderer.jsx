import React from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

const MarkdownRenderer = ({ content }) => {
  return (
    <div className="markdown-body">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
        // 1. Paragrafi
        p: ({ node, ...props }) => <p className="mb-3 break-words leading-relaxed" {...props} />,
        
        // 2. Grassetto (**testo**)
        strong: ({ node, ...props }) => <strong {...props} />,
        
        // 3. Titoli (# ## ###)
        h1: ({ node, ...props }) => <h1 className="mb-3 mt-5 border-b border-[#2b2c27] pb-2 font-serif text-xl font-normal text-text" {...props} />,
        h2: ({ node, ...props }) => <h2 className="mb-2 mt-4 font-serif text-lg font-normal text-text" {...props} />,
        h3: ({ node, ...props }) => <h3 className="mb-2 mt-3 text-sm font-semibold text-text" {...props} />,

        // 4. Liste (- item)
        ul: ({ node, ...props }) => <ul className="list-disc list-inside mb-2 pl-2 space-y-1" {...props} />,
        ol: ({ node, ...props }) => <ol className="list-decimal list-inside mb-2 pl-2 space-y-1" {...props} />,
        li: ({ node, ...props }) => <li className="text-inherit" {...props} />,

        // 5. Code Blocks (```code```)
        code: ({ node, inline, className, children, ...props }) => {
          return inline ? (
            <code className="rounded px-1 py-0.5 font-mono text-[.9em]" {...props}>
              {children}
            </code>
          ) : (
            <pre className="my-3 overflow-x-auto rounded-lg p-3 font-mono text-[11px] text-[#cbcfc5]">
              <code {...props}>{children}</code>
            </pre>
          )
        },

        // 6. Tabelle
        table: ({ node, ...props }) => <div className="my-3 overflow-x-auto"><table className="min-w-full border-collapse overflow-hidden rounded-lg border border-[#30312c]" {...props} /></div>,
        th: ({ node, ...props }) => <th className="border-b border-[#30312c] bg-[#1c1d1a] px-3 py-2 text-left text-[9px] font-semibold uppercase tracking-wider" {...props} />,
        td: ({ node, ...props }) => <td className="border-b border-[#292a26] px-3 py-2 text-xs" {...props} />,
        
        // 7. Link
        a: ({ node, ...props }) => <a className="cursor-pointer" target="_blank" rel="noopener noreferrer" {...props} />,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  )
}

export default MarkdownRenderer
