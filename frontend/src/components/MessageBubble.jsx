import React from 'react'

export default function MessageBubble({ message }) {
  const { role, content, citations } = message
  const isUser = role === 'user'

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
      <div className={`max-w-[75%] ${isUser ? 'items-end' : 'items-start'} flex flex-col`}>
        <div
          className={`px-4 py-3 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap ${
            isUser
              ? 'bg-blue-600 text-white rounded-br-sm'
              : 'bg-gray-700 text-gray-100 rounded-bl-sm'
          }`}
        >
          {content}
        </div>
        {!isUser && citations && citations.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-2">
            {citations.map((c, i) => (
              <span
                key={i}
                className="bg-gray-600 text-gray-300 text-xs px-2 py-0.5 rounded-full"
              >
                {c.subject} Wk{c.week} p{c.page_num}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
