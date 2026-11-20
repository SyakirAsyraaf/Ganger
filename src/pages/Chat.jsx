// src/pages/Chat.jsx
import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import {
  fetchCollaborationGroups,
  fetchGroupChatHistory,
  sendGroupChatMessage,
} from '../services/migrationService'

export default function Chat() {
  const nav = useNavigate()
  const { user } = useAuth()

  const [groups, setGroups] = useState([])
  const [selectedGroupId, setSelectedGroupId] = useState(null)
  const [messages, setMessages] = useState([])
  const [searchTerm, setSearchTerm] = useState('')

  // UC-51: Compose Message State
  const [messageText, setMessageText] = useState('')
  const [attachmentRef, setAttachmentRef] = useState('')

  const [loadingGroups, setLoadingGroups] = useState(true)
  const [loadingMessages, setLoadingMessages] = useState(false)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  const bottomRef = useRef(null)

  useEffect(() => {
    let active = true
    setLoadingGroups(true)
    fetchCollaborationGroups({ userId: user?.id, role: user?.role || 'user' })
      .then((list) => {
        if (!active) return
        setGroups(list)
        setSelectedGroupId((prev) =>
          prev && list.some((g) => g.id === prev) ? prev : list[0]?.id || null
        )
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load collaboration groups.')
      })
      .finally(() => {
        if (active) setLoadingGroups(false)
      })

    return () => {
      active = false
    }
  }, [user?.id, user?.role])

  // UC-52: Load Group Chat History whenever selectedGroupId or searchTerm changes
  const loadMessages = async (groupId = selectedGroupId, search = searchTerm) => {
    if (!groupId) {
      setMessages([])
      return
    }
    setLoadingMessages(true)
    setError('')
    try {
      const history = await fetchGroupChatHistory(groupId, search)
      setMessages(history)
    } catch (err) {
      setError(err.message || 'Failed to load group chat history.')
    } finally {
      setLoadingMessages(false)
    }
  }

  useEffect(() => {
    loadMessages(selectedGroupId, searchTerm)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedGroupId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length])

  // UC-51: Send Message in Group Chat
  const handleSendMessage = async (e) => {
    e.preventDefault()
    if (!selectedGroupId || !messageText.trim()) return
    setSending(true)
    setError('')
    try {
      const saved = await sendGroupChatMessage(selectedGroupId, {
        sender_id: user?.id || 0,
        sender_name: user?.name || 'Team Member',
        sender_role: user?.role || 'user',
        message_text: messageText.trim(),
        attachment_ref: attachmentRef.trim(),
      })
      setMessages((prev) => [...prev, saved])
      setMessageText('')
      setAttachmentRef('')
    } catch (err) {
      setError(err.message || 'Failed to send message.')
    } finally {
      setSending(false)
    }
  }

  const selectedGroup = groups.find((g) => g.id === selectedGroupId) || null

  return (
    <>
      <Topbar
        title="Group Collaboration Chat"
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              className="btn-sm btn-sm-secondary"
              onClick={() => loadMessages(selectedGroupId, searchTerm)}
              disabled={!selectedGroupId || loadingMessages}
            >
              Refresh History
            </button>
            <button className="btn-sm btn-sm-primary" onClick={() => nav('/team')}>
              View Members &amp; Progress (UC-49 / UC-50)
            </button>
          </div>
        }
      />

      <div className="page-wrap">
        {error && (
          <div
            style={{
              background: '#FEF2F2',
              border: '1px solid #FECACA',
              color: '#DC2626',
              fontSize: 12.5,
              padding: '10px 14px',
              borderRadius: 8,
              marginBottom: 16,
            }}
          >
            {error}
          </div>
        )}

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '280px 1fr',
            gap: 18,
            alignItems: 'start',
          }}
        >
          {/* Left Sidebar: Collaboration Channels */}
          <Panel
            title={`Your Groups (${groups.length})`}
            actions={<StatusPill type="info">Channels</StatusPill>}
            noPad
          >
            {groups.length === 0 ? (
              <div style={{ padding: 20, fontSize: 12.5, color: '#737373', textAlign: 'center' }}>
                {loadingGroups
                  ? 'Loading channels...'
                  : 'No collaboration groups assigned yet.'}
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column' }}>
                {groups.map((g) => {
                  const isActive = g.id === selectedGroupId
                  return (
                    <div
                      key={g.id}
                      onClick={() => setSelectedGroupId(g.id)}
                      style={{
                        padding: '12px 14px',
                        cursor: 'pointer',
                        borderBottom: '1px solid #EDEDED',
                        background: isActive ? '#F5F3FF' : '#FFFFFF',
                        borderLeft: isActive ? '3px solid #7C3AED' : '3px solid transparent',
                      }}
                    >
                      <div style={{ fontSize: 13, fontWeight: 600, color: '#171717' }}>
                        # {g.name}
                      </div>
                      <div style={{ fontSize: 11, color: '#737373', marginTop: 3 }}>
                        {g.member_count ?? 0} members · Progress {g.progress?.progress_percent ?? 0}%
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </Panel>

          {/* Right Main Pane: UC-52 Chat History + UC-51 Message Composer */}
          <Panel
            title={
              selectedGroup
                ? `# ${selectedGroup.name} · Group Chat History (UC-52)`
                : 'Group Chat History'
            }
            actions={
              selectedGroup && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault()
                    loadMessages(selectedGroupId, searchTerm)
                  }}
                  style={{ display: 'flex', gap: 6 }}
                >
                  <input
                    type="text"
                    className="form-input"
                    style={{ fontSize: 11.5, padding: '4px 8px', width: 170 }}
                    placeholder="Search chat history..."
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                  />
                  <button type="submit" className="btn-sm btn-sm-secondary">
                    Search
                  </button>
                </form>
              )
            }
          >
            {!selectedGroup ? (
              <div style={{ padding: 36, textAlign: 'center', fontSize: 13, color: '#737373' }}>
                Select a collaboration group on the left to view chat history and post updates.
              </div>
            ) : (
              <>
                {/* UC-52: Chronological Message Feed */}
                <div
                  style={{
                    height: 390,
                    overflowY: 'auto',
                    padding: '12px 14px',
                    background: '#FAFAFA',
                    border: '1px solid #EDEDED',
                    borderRadius: 8,
                    marginBottom: 14,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 10,
                  }}
                >
                  {messages.length === 0 ? (
                    <div
                      style={{
                        margin: 'auto',
                        textAlign: 'center',
                        fontSize: 12.5,
                        color: '#737373',
                      }}
                    >
                      {loadingMessages
                        ? 'Loading group chat history...'
                        : 'No messages in this group yet. Start the migration discussion below.'}
                    </div>
                  ) : (
                    messages.map((msg) => {
                      const isMine = Number(msg.sender_id) === Number(user?.id)
                      return (
                        <div
                          key={msg.id}
                          style={{
                            alignSelf: isMine ? 'flex-end' : 'flex-start',
                            maxWidth: '78%',
                            background: isMine ? '#EDE9FE' : '#FFFFFF',
                            border: isMine ? '1px solid #DDD6FE' : '1px solid #E5E7EB',
                            borderRadius: 10,
                            padding: '9px 12px',
                          }}
                        >
                          <div
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              gap: 8,
                              marginBottom: 4,
                              fontSize: 11,
                            }}
                          >
                            <strong style={{ color: '#171717' }}>{msg.sender_name}</strong>
                            <span
                              style={{
                                textTransform: 'uppercase',
                                fontSize: 9.5,
                                padding: '1px 5px',
                                borderRadius: 4,
                                background: '#F3F4F6',
                                color: '#525252',
                              }}
                            >
                              {msg.sender_role}
                            </span>
                            <span style={{ color: '#737373', marginLeft: 'auto' }}>
                              {msg.created_at}
                            </span>
                          </div>

                          <div
                            style={{
                              fontSize: 12.5,
                              color: '#1F2937',
                              lineHeight: 1.45,
                              whiteSpace: 'pre-wrap',
                            }}
                          >
                            {msg.message_text}
                          </div>

                          {msg.attachment_ref && (
                            <div
                              style={{
                                marginTop: 6,
                                display: 'inline-block',
                                fontFamily: 'JetBrains Mono',
                                fontSize: 11,
                                padding: '2px 7px',
                                borderRadius: 5,
                                background: '#F3F4F6',
                                color: '#4C1D95',
                                border: '1px solid #E5E7EB',
                              }}
                            >
                              Ref: {msg.attachment_ref}
                            </div>
                          )}
                        </div>
                      )
                    })
                  )}
                  <div ref={bottomRef} />
                </div>

                {/* UC-51: Send Message in Group Chat */}
                <form onSubmit={handleSendMessage}>
                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: '1fr 210px auto',
                      gap: 8,
                      alignItems: 'center',
                    }}
                  >
                    <input
                      type="text"
                      className="form-input"
                      style={{ fontSize: 12.5, padding: '8px 11px' }}
                      placeholder={`Message #${selectedGroup.name} (UC-51)...`}
                      value={messageText}
                      onChange={(e) => setMessageText(e.target.value)}
                      disabled={sending}
                    />
                    <input
                      type="text"
                      className="form-input"
                      style={{
                        fontSize: 12,
                        padding: '8px 10px',
                        fontFamily: 'JetBrains Mono',
                      }}
                      placeholder="File tag (e.g. MainView.swift)"
                      value={attachmentRef}
                      onChange={(e) => setAttachmentRef(e.target.value)}
                      disabled={sending}
                    />
                    <button
                      type="submit"
                      className="btn-sm btn-sm-primary"
                      disabled={sending || !messageText.trim()}
                    >
                      {sending ? 'Sending...' : 'Send Message'}
                    </button>
                  </div>
                </form>
              </>
            )}
          </Panel>
        </div>
      </div>
    </>
  )
}