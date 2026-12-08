import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Plus, Send } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

interface ChatMsg {
  role: 'user' | 'assistant'
  content: string
  evidence?: any
}

const PROMPT_CHIPS = [
  'What are the important findings in this dataset?',
  'Which columns contain missing values?',
  'Compare trained model performance',
]

export const GenesisChat: React.FC = () => {
  const { activeProjectId, activeDatasetId, addToast } = useAppStore()
  const [input, setInput] = useState('')
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      role: 'assistant',
      content:
        'Ask me about your dataset, missing values, correlations, or trained model comparisons. All answers are backed by allowlisted deterministic analytical tools.',
    },
  ])

  const { data: conversations = [], refetch: refetchConvs } = useQuery({
    queryKey: ['chat-conversations', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/chat/conversations/${activeProjectId}`)).data,
  })

  const chatMutation = useMutation({
    mutationFn: async (msg: string) =>
      (
        await api.post('/chat', {
          project_id: activeProjectId,
          dataset_id: activeDatasetId,
          conversation_id: conversationId,
          message: msg,
        })
      ).data,
    onSuccess: (res) => {
      setConversationId(res.conversation_id)
      setMessages((prev) => [...prev, { role: 'assistant', content: res.reply, evidence: res.evidence }])
      refetchConvs()
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  if (!activeProjectId) {
    return <EmptyState title="No active project" description="Select a project first to chat with GENESIS AI." />
  }

  const sendMessage = (text: string) => {
    const q = text.trim()
    if (!q) return
    setMessages((prev) => [...prev, { role: 'user', content: q }])
    setInput('')
    chatMutation.mutate(q)
  }

  return (
    <div className="space-y-4 h-full flex flex-col">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold">GENESIS AI Chat</h1>
        <button
          onClick={() => {
            setConversationId(null)
            setMessages([
              {
                role: 'assistant',
                content: 'Started a new analysis thread. Ask about your active dataset or models!',
              },
            ])
          }}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 hover:border-sky-500/40 text-xs"
        >
          <Plus size={13} /> New Chat
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4 flex-1 min-h-[460px]">
        <Card title="Conversations" className="lg:col-span-1 overflow-y-auto max-h-[520px]">
          <div className="space-y-1.5 text-xs">
            {conversations.map((c: any) => (
              <button
                key={c.id}
                onClick={() => {
                  setConversationId(c.id)
                  setMessages(c.messages || [])
                }}
                className={`w-full text-left px-3 py-2 rounded-lg truncate ${
                  conversationId === c.id ? 'bg-sky-500/20 text-sky-300' : 'hover:bg-slate-800/70 text-slate-300'
                }`}
              >
                {c.title}
              </button>
            ))}
            {conversations.length === 0 && <p className="text-slate-500">No saved chats yet.</p>}
          </div>
        </Card>

        <Card className="lg:col-span-3 flex flex-col min-h-[460px]">
          <div className="flex flex-wrap gap-2 mb-3">
            {PROMPT_CHIPS.map((chip) => (
              <button
                key={chip}
                onClick={() => sendMessage(chip)}
                className="px-2.5 py-1 rounded-full bg-slate-900 border border-slate-700 hover:border-sky-500/40 text-[11px] text-slate-300"
              >
                {chip}
              </button>
            ))}
          </div>

          <div className="flex-1 overflow-y-auto space-y-3 mb-4 pr-2 max-h-[360px]">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div
                  className={`max-w-2xl rounded-xl px-4 py-3 text-xs ${
                    m.role === 'user'
                      ? 'bg-sky-600 text-white'
                      : 'bg-slate-900 border border-slate-800 text-slate-200'
                  }`}
                >
                  <p>{m.content}</p>
                  {m.evidence?.tools_executed?.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {m.evidence.tools_executed.map((t: string) => (
                        <Badge key={t} label={`tool: ${t}`} tone="info" />
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault()
              sendMessage(input)
            }}
            className="flex gap-2 border-t border-slate-800 pt-3"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about missing values, correlations, or model comparisons..."
              className="flex-1 rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              disabled={chatMutation.isPending}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold"
            >
              <Send size={14} /> Send
            </button>
          </form>
        </Card>
      </div>
    </div>
  )
}
