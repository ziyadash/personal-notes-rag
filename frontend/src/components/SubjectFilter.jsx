import React from 'react'

export default function SubjectFilter({ subjects, value, onChange }) {
  return (
    <select
      value={value}
      onChange={e => onChange(e.target.value)}
      className="bg-gray-700 text-gray-200 border border-gray-600 rounded-md px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
    >
      <option value="">All subjects</option>
      {subjects.map(s => (
        <option key={s} value={s}>{s}</option>
      ))}
    </select>
  )
}
