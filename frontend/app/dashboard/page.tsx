'use client';

import { useState, useRef, useEffect, useCallback } from 'react';

// ──────────────────────────────────────────────────────
// Types
// ──────────────────────────────────────────────────────
interface Question {
  paper_id: string;
  question_number: number;
  content_description: string;
  topic_tags: string[];
  marks: number | null;
  image_path: string | null;
  similarity_score?: number;
}

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
}

type ActiveView = 'search' | 'exam' | 'grade' | 'chat';

// ──────────────────────────────────────────────────────
// Helpers
// ──────────────────────────────────────────────────────
function decodeSeasonYear(paper_id: string) {
  const parts = paper_id.split('_');
  if (parts.length < 2) return paper_id;
  const seasonMap: Record<string, string> = { m: 'Mar', s: 'Jun', w: 'Nov' };
  const code = parts[1][0];
  const yr = parts[1].slice(1);
  const paper = parts[3] || '';
  return `${seasonMap[code] || code}/20${yr} P${paper}`;
}

function TopicBadge({ tag }: { tag: string }) {
  const colors = ['#6366f1','#8b5cf6','#ec4899','#14b8a6','#f59e0b','#10b981','#3b82f6'];
  const color = colors[Math.abs(tag.charCodeAt(0) + tag.length) % colors.length];
  return (
    <span style={{
      background: `${color}22`, color, border: `1px solid ${color}44`,
      borderRadius: 6, padding: '2px 8px', fontSize: 11, fontWeight: 600,
      letterSpacing: '0.02em',
    }}>
      {tag}
    </span>
  );
}

function QuestionCard({ q, onGrade }: { q: Question; onGrade: (q: Question) => void }) {
  const [expanded, setExpanded] = useState(false);
  const [showImage, setShowImage] = useState(false);
  
  return (
    <>
      {showImage && q.image_path && (
        <div 
          onClick={() => setShowImage(false)}
          style={{
            position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
            background: 'rgba(0,0,0,0.85)', zIndex: 9999,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            cursor: 'zoom-out', padding: 40
          }}
        >
          <img 
            src={q.image_path} 
            alt="Full question image" 
            style={{ 
              maxWidth: '100%', maxHeight: '100%', 
              objectFit: 'contain', borderRadius: 8,
              boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.5)',
              background: '#fff' 
            }} 
          />
        </div>
      )}
      <div style={{
        background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)',
        borderRadius: 12, padding: '16px 20px', transition: 'all 0.2s',
        cursor: 'pointer',
      }}
        onClick={(e) => {
          // Only expand text if they didn't click the Grade button or image
          if ((e.target as HTMLElement).tagName !== 'BUTTON' && (e.target as HTMLElement).tagName !== 'IMG') {
             setExpanded(!expanded);
          }
        }}
        onMouseEnter={e => (e.currentTarget.style.borderColor = 'rgba(99,102,241,0.5)')}
        onMouseLeave={e => (e.currentTarget.style.borderColor = 'rgba(255,255,255,0.08)')}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
        <div style={{ flex: 1 }}>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 8, flexWrap: 'wrap' }}>
            <span style={{ fontWeight: 700, color: '#6366f1', fontSize: 13 }}>
              Q{q.question_number}
            </span>
            <span style={{ color: 'rgba(255,255,255,0.45)', fontSize: 12 }}>
              {decodeSeasonYear(q.paper_id)}
            </span>
            {q.marks && (
              <span style={{
                background: 'rgba(16,185,129,0.15)', color: '#10b981',
                borderRadius: 6, padding: '1px 7px', fontSize: 11, fontWeight: 700,
              }}>
                [{q.marks}m]
              </span>
            )}
          </div>
          <p style={{
            color: 'rgba(255,255,255,0.75)', fontSize: 13, lineHeight: 1.6, margin: 0,
            display: '-webkit-box', WebkitLineClamp: expanded ? 'unset' : 2,
            WebkitBoxOrient: 'vertical', overflow: 'hidden',
          }}>
            {q.content_description}
          </p>
          {q.content_description.length > 120 && (
            <button
              onClick={e => { e.stopPropagation(); setExpanded(!expanded); }}
              style={{ background: 'none', border: 'none', color: '#6366f1', fontSize: 12, cursor: 'pointer', padding: '4px 0 0' }}
            >
              {expanded ? 'Show less' : 'Read more'}
            </button>
          )}
          {(q.topic_tags || []).length > 0 && (
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 10 }}>
              {(q.topic_tags || []).map(t => <TopicBadge key={t} tag={t} />)}
            </div>
          )}
        </div>
        {q.image_path && (
          <img 
            src={q.image_path} 
            alt="question thumbnail" 
            onClick={(e) => { e.stopPropagation(); setShowImage(true); }}
            style={{
              width: 120, height: 90, objectFit: 'cover', borderRadius: 8,
              border: '1px solid rgba(255,255,255,0.2)', flexShrink: 0,
              cursor: 'zoom-in', background: '#fff',
              boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)'
            }} 
          />
        )}
      </div>
      <div style={{ marginTop: 12, display: 'flex', gap: 8 }}>
        <button
          onClick={() => onGrade(q)}
          style={{
            background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
            border: 'none', borderRadius: 8, color: '#fff', fontSize: 12,
            fontWeight: 600, padding: '6px 14px', cursor: 'pointer',
          }}
        >
          Grade My Answer
        </button>
      </div>
      </div>
    </>
  );
}

// ──────────────────────────────────────────────────────
// SEARCH VIEW
// ──────────────────────────────────────────────────────
function SearchView({ onGrade }: { onGrade: (q: Question) => void }) {
  const [query, setQuery] = useState('');
  const [topic, setTopic] = useState('');
  const [year, setYear] = useState('');
  const [results, setResults] = useState<Question[]>([]);
  const [loading, setLoading] = useState(false);
  const [queried, setQueried] = useState(false);

  const search = useCallback(async () => {
    setLoading(true);
    setQueried(true);
    try {
      const params = new URLSearchParams();
      if (query) params.set('q', query);
      if (topic) params.set('topic', topic);
      if (year) params.set('year', year);
      params.set('limit', '20');
      const res = await fetch(`/api/agent/search?${params}`);
      const data = await res.json();
      setResults(data.results || []);
    } catch {
      setResults([]);
    } finally {
      setLoading(false);
    }
  }, [query, topic, year]);

  // Load on mount
  useEffect(() => { search(); }, []);

  return (
    <div>
      {/* Search Bar */}
      <div style={{
        background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.1)',
        borderRadius: 16, padding: 20, marginBottom: 24,
      }}>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <input
            value={query}
            onChange={e => setQuery(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && search()}
            placeholder="Search questions... e.g. 'radioactive decay' or 'lens refraction'"
            style={{
              flex: 1, minWidth: 240, background: 'rgba(255,255,255,0.06)',
              border: '1px solid rgba(255,255,255,0.1)', borderRadius: 10,
              color: '#fff', padding: '10px 16px', fontSize: 14, outline: 'none',
            }}
          />
          <input
            value={topic}
            onChange={e => setTopic(e.target.value)}
            placeholder="Topic filter..."
            style={{
              width: 160, background: 'rgba(255,255,255,0.06)',
              border: '1px solid rgba(255,255,255,0.1)', borderRadius: 10,
              color: '#fff', padding: '10px 14px', fontSize: 14, outline: 'none',
            }}
          />
          <select
            value={year}
            onChange={e => setYear(e.target.value)}
            style={{
              background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: 10, color: '#fff', padding: '10px 14px', fontSize: 14, outline: 'none',
            }}
          >
            <option value="">Any year</option>
            {['24','23','22','21','20','19','18'].map(y => (
              <option key={y} value={y}>20{y}</option>
            ))}
          </select>
          <button
            onClick={search}
            disabled={loading}
            style={{
              background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
              border: 'none', borderRadius: 10, color: '#fff',
              padding: '10px 20px', fontSize: 14, fontWeight: 700, cursor: 'pointer',
              opacity: loading ? 0.7 : 1,
            }}
          >
            {loading ? '...' : 'Search'}
          </button>
        </div>
      </div>

      {/* Results */}
      {loading && (
        <div style={{ textAlign: 'center', color: 'rgba(255,255,255,0.4)', padding: 40 }}>
          Searching question bank...
        </div>
      )}
      {!loading && queried && results.length === 0 && (
        <div style={{ textAlign: 'center', color: 'rgba(255,255,255,0.4)', padding: 40 }}>
          No questions found. Try a different search term.
        </div>
      )}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {results.map((q, i) => (
          <QuestionCard key={`${q.paper_id}-${q.question_number}-${i}`} q={q} onGrade={onGrade} />
        ))}
      </div>
    </div>
  );
}

// ──────────────────────────────────────────────────────
// EXAM BUILDER VIEW
// ──────────────────────────────────────────────────────
function ExamBuilderView() {
  const [topics, setTopics] = useState('Waves, Thermal Physics');
  const [totalMarks, setTotalMarks] = useState(30);
  const [yearFilter, setYearFilter] = useState('2023 and 2024');
  const [loading, setLoading] = useState(false);
  const [exam, setExam] = useState('');
  const [error, setError] = useState('');

  const build = async () => {
    setLoading(true);
    setExam('');
    setError('');
    try {
      const res = await fetch('/api/agent/exam', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topics, total_marks: totalMarks, year_filter: yearFilter }),
      });
      const data = await res.json();
      if (data.error) setError(data.error);
      else setExam(data.exam || '');
    } catch (e: unknown) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div style={{
        background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.1)',
        borderRadius: 16, padding: 24, marginBottom: 24,
      }}>
        <h3 style={{ color: '#fff', margin: '0 0 20px', fontSize: 16, fontWeight: 700 }}>
          Configure Your Practice Exam
        </h3>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 16, marginBottom: 20 }}>
          <div>
            <label style={{ color: 'rgba(255,255,255,0.6)', fontSize: 12, fontWeight: 600, display: 'block', marginBottom: 8 }}>
              TOPICS
            </label>
            <input
              value={topics}
              onChange={e => setTopics(e.target.value)}
              placeholder="e.g. Waves, Thermal Physics"
              style={{
                width: '100%', background: 'rgba(255,255,255,0.06)',
                border: '1px solid rgba(255,255,255,0.12)', borderRadius: 10,
                color: '#fff', padding: '10px 14px', fontSize: 14, outline: 'none', boxSizing: 'border-box',
              }}
            />
          </div>
          <div>
            <label style={{ color: 'rgba(255,255,255,0.6)', fontSize: 12, fontWeight: 600, display: 'block', marginBottom: 8 }}>
              TOTAL MARKS
            </label>
            <input
              type="number"
              value={totalMarks}
              onChange={e => setTotalMarks(Number(e.target.value))}
              min={10} max={80}
              style={{
                width: '100%', background: 'rgba(255,255,255,0.06)',
                border: '1px solid rgba(255,255,255,0.12)', borderRadius: 10,
                color: '#fff', padding: '10px 14px', fontSize: 14, outline: 'none', boxSizing: 'border-box',
              }}
            />
          </div>
          <div>
            <label style={{ color: 'rgba(255,255,255,0.6)', fontSize: 12, fontWeight: 600, display: 'block', marginBottom: 8 }}>
              PAPER YEARS
            </label>
            <input
              value={yearFilter}
              onChange={e => setYearFilter(e.target.value)}
              placeholder="e.g. 2023 and 2024"
              style={{
                width: '100%', background: 'rgba(255,255,255,0.06)',
                border: '1px solid rgba(255,255,255,0.12)', borderRadius: 10,
                color: '#fff', padding: '10px 14px', fontSize: 14, outline: 'none', boxSizing: 'border-box',
              }}
            />
          </div>
        </div>
        <button
          onClick={build}
          disabled={loading}
          style={{
            background: loading ? 'rgba(99,102,241,0.5)' : 'linear-gradient(135deg, #6366f1, #8b5cf6)',
            border: 'none', borderRadius: 12, color: '#fff',
            padding: '12px 28px', fontSize: 15, fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer',
            transition: 'all 0.2s',
          }}
        >
          {loading ? 'Building Exam Paper...' : 'Build Exam Paper'}
        </button>
        {loading && (
          <p style={{ color: 'rgba(255,255,255,0.4)', fontSize: 13, marginTop: 12 }}>
            The Examiner Agent is searching and assembling your paper. This takes ~30 seconds...
          </p>
        )}
      </div>

      {error && (
        <div style={{
          background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.3)',
          borderRadius: 12, padding: 16, color: '#ef4444', fontSize: 14,
        }}>
          {error}
        </div>
      )}

      {exam && (
        <div style={{
          background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(99,102,241,0.3)',
          borderRadius: 16, padding: 28,
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
            <h3 style={{ color: '#fff', margin: 0, fontSize: 16, fontWeight: 700 }}>
              Generated Exam Paper
            </h3>
            <button
              onClick={() => navigator.clipboard.writeText(exam)}
              style={{
                background: 'rgba(99,102,241,0.2)', border: '1px solid rgba(99,102,241,0.4)',
                borderRadius: 8, color: '#6366f1', padding: '6px 14px', fontSize: 12,
                fontWeight: 600, cursor: 'pointer',
              }}
            >
              Copy
            </button>
          </div>
          <pre style={{
            color: 'rgba(255,255,255,0.8)', fontSize: 13, lineHeight: 1.8,
            whiteSpace: 'pre-wrap', wordBreak: 'break-word', margin: 0,
            fontFamily: 'Inter, system-ui, sans-serif',
          }}>
            {exam}
          </pre>
        </div>
      )}
    </div>
  );
}

// ──────────────────────────────────────────────────────
// GRADE VIEW
// ──────────────────────────────────────────────────────
function GradeView({ initialQuestion }: { initialQuestion: Question | null }) {
  const [paperId, setPaperId] = useState(initialQuestion?.paper_id || '');
  const [qNum, setQNum] = useState(initialQuestion ? String(initialQuestion.question_number) : '');
  const [answerText, setAnswerText] = useState('');
  const [imageB64, setImageB64] = useState('');
  const [inputMode, setInputMode] = useState<'text' | 'image'>('text');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (initialQuestion) {
      setPaperId(initialQuestion.paper_id);
      setQNum(String(initialQuestion.question_number));
    }
  }, [initialQuestion]);

  const handleImageUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = ev => {
      const b64 = (ev.target?.result as string).split(',')[1];
      setImageB64(b64);
    };
    reader.readAsDataURL(file);
  };

  const grade = async () => {
    if (!paperId || !qNum) { setError('Please enter paper ID and question number'); return; }
    if (inputMode === 'text' && !answerText.trim()) { setError('Please type your answer'); return; }
    if (inputMode === 'image' && !imageB64) { setError('Please upload an image'); return; }

    setLoading(true);
    setResult('');
    setError('');

    const student_answer = inputMode === 'image' ? `IMAGE:${imageB64}` : answerText;

    try {
      const res = await fetch('/api/agent/grade', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ paper_id: paperId, question_number: parseInt(qNum), student_answer }),
      });
      const data = await res.json();
      if (data.error) setError(data.error);
      else setResult(data.grading || '');
    } catch (e: unknown) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
        <div>
          <label style={{ color: 'rgba(255,255,255,0.6)', fontSize: 12, fontWeight: 600, display: 'block', marginBottom: 8 }}>
            PAPER ID
          </label>
          <input
            value={paperId}
            onChange={e => setPaperId(e.target.value)}
            placeholder="e.g. 0625_m23_qp_32"
            style={{
              width: '100%', background: 'rgba(255,255,255,0.06)',
              border: '1px solid rgba(255,255,255,0.12)', borderRadius: 10,
              color: '#fff', padding: '10px 14px', fontSize: 14, outline: 'none', boxSizing: 'border-box',
            }}
          />
        </div>
        <div>
          <label style={{ color: 'rgba(255,255,255,0.6)', fontSize: 12, fontWeight: 600, display: 'block', marginBottom: 8 }}>
            QUESTION NUMBER
          </label>
          <input
            value={qNum}
            onChange={e => setQNum(e.target.value)}
            placeholder="e.g. 4"
            type="number"
            style={{
              width: '100%', background: 'rgba(255,255,255,0.06)',
              border: '1px solid rgba(255,255,255,0.12)', borderRadius: 10,
              color: '#fff', padding: '10px 14px', fontSize: 14, outline: 'none', boxSizing: 'border-box',
            }}
          />
        </div>
      </div>

      {/* Input mode toggle */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
        {(['text', 'image'] as const).map(mode => (
          <button
            key={mode}
            onClick={() => setInputMode(mode)}
            style={{
              background: inputMode === mode ? 'linear-gradient(135deg,#6366f1,#8b5cf6)' : 'rgba(255,255,255,0.06)',
              border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8,
              color: '#fff', padding: '8px 18px', fontSize: 13, fontWeight: 600, cursor: 'pointer',
            }}
          >
            {mode === 'text' ? 'Type Answer' : 'Upload Handwritten Photo'}
          </button>
        ))}
      </div>

      {inputMode === 'text' ? (
        <textarea
          value={answerText}
          onChange={e => setAnswerText(e.target.value)}
          placeholder="Type your answer here..."
          style={{
            width: '100%', minHeight: 160, background: 'rgba(255,255,255,0.06)',
            border: '1px solid rgba(255,255,255,0.12)', borderRadius: 12,
            color: '#fff', padding: 16, fontSize: 14, outline: 'none',
            resize: 'vertical', boxSizing: 'border-box', lineHeight: 1.6,
          }}
        />
      ) : (
        <div
          onClick={() => fileRef.current?.click()}
          style={{
            border: '2px dashed rgba(99,102,241,0.5)', borderRadius: 12,
            padding: 40, textAlign: 'center', cursor: 'pointer',
            background: 'rgba(99,102,241,0.05)', transition: 'all 0.2s',
          }}
          onMouseEnter={e => (e.currentTarget.style.borderColor = '#6366f1')}
          onMouseLeave={e => (e.currentTarget.style.borderColor = 'rgba(99,102,241,0.5)')}
        >
          {imageB64 ? (
            <div>
              <img src={`data:image/jpeg;base64,${imageB64}`} alt="answer"
                style={{ maxHeight: 200, borderRadius: 8 }} />
              <p style={{ color: 'rgba(255,255,255,0.5)', fontSize: 12, margin: '8px 0 0' }}>
                Click to change
              </p>
            </div>
          ) : (
            <>
              <div style={{ fontSize: 32 }}>📷</div>
              <p style={{ color: 'rgba(255,255,255,0.6)', margin: '8px 0 0', fontSize: 14 }}>
                Upload a photo of your handwritten answer
              </p>
              <p style={{ color: 'rgba(255,255,255,0.35)', margin: '4px 0 0', fontSize: 12 }}>
                AI will read your writing using vision AI (no OCR needed)
              </p>
            </>
          )}
          <input ref={fileRef} type="file" accept="image/*" onChange={handleImageUpload} style={{ display: 'none' }} />
        </div>
      )}

      {error && (
        <div style={{ color: '#ef4444', fontSize: 13, marginTop: 10 }}>{error}</div>
      )}

      <button
        onClick={grade}
        disabled={loading}
        style={{
          marginTop: 16, background: loading ? 'rgba(99,102,241,0.5)' : 'linear-gradient(135deg,#6366f1,#8b5cf6)',
          border: 'none', borderRadius: 12, color: '#fff',
          padding: '12px 28px', fontSize: 15, fontWeight: 700,
          cursor: loading ? 'not-allowed' : 'pointer', transition: 'all 0.2s',
        }}
      >
        {loading ? 'Grading...' : 'Grade My Answer'}
      </button>
      {loading && (
        <p style={{ color: 'rgba(255,255,255,0.4)', fontSize: 13, marginTop: 8 }}>
          AI examiner is reading your answer against the mark scheme...
        </p>
      )}

      {result && (
        <div style={{
          marginTop: 20, background: 'rgba(16,185,129,0.08)', border: '1px solid rgba(16,185,129,0.25)',
          borderRadius: 16, padding: 24,
        }}>
          <h3 style={{ color: '#10b981', margin: '0 0 16px', fontSize: 15, fontWeight: 700 }}>
            Grading Result
          </h3>
          <pre style={{
            color: 'rgba(255,255,255,0.85)', fontSize: 13.5, lineHeight: 1.8,
            whiteSpace: 'pre-wrap', wordBreak: 'break-word', margin: 0,
            fontFamily: 'Inter, system-ui, sans-serif',
          }}>
            {result}
          </pre>
        </div>
      )}
    </div>
  );
}

// ──────────────────────────────────────────────────────
// CHAT VIEW
// ──────────────────────────────────────────────────────
function ChatView() {
  const [messages, setMessages] = useState<ChatMessage[]>([{
    role: 'assistant',
    content: 'Hi! I\'m the EduQ Agent. I can help you find past paper questions, explain topics, build practice exams, or answer queries about your IGCSE papers. What would you like to do?',
    timestamp: Date.now(),
  }]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = async () => {
    const text = input.trim();
    if (!text || loading) return;
    setInput('');
    const userMsg: ChatMessage = { role: 'user', content: text, timestamp: Date.now() };
    setMessages(prev => [...prev, userMsg]);
    setLoading(true);

    try {
      const res = await fetch('/api/agent/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, thread_id: 'web-session' }),
      });
      const data = await res.json();
      const answer = data.answer || data.error || 'Sorry, something went wrong.';
      setMessages(prev => [...prev, { role: 'assistant', content: answer, timestamp: Date.now() }]);
    } catch {
      setMessages(prev => [...prev, { role: 'assistant', content: 'Connection error. Please try again.', timestamp: Date.now() }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 200px)' }}>
      {/* Messages */}
      <div style={{ flex: 1, overflowY: 'auto', paddingBottom: 16 }}>
        {messages.map((m, i) => (
          <div
            key={i}
            style={{
              display: 'flex', justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start',
              marginBottom: 16,
            }}
          >
            <div style={{
              maxWidth: '75%', padding: '12px 18px', borderRadius: m.role === 'user' ? '18px 18px 4px 18px' : '18px 18px 18px 4px',
              background: m.role === 'user'
                ? 'linear-gradient(135deg,#6366f1,#8b5cf6)'
                : 'rgba(255,255,255,0.06)',
              border: m.role === 'user' ? 'none' : '1px solid rgba(255,255,255,0.08)',
              color: '#fff', fontSize: 14, lineHeight: 1.6,
              whiteSpace: 'pre-wrap', wordBreak: 'break-word',
            }}>
              {m.content}
            </div>
          </div>
        ))}
        {loading && (
          <div style={{ display: 'flex', justifyContent: 'flex-start', marginBottom: 16 }}>
            <div style={{
              padding: '12px 18px', borderRadius: '18px 18px 18px 4px',
              background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.08)',
              color: 'rgba(255,255,255,0.4)', fontSize: 14,
            }}>
              Agent is thinking...
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div style={{
        display: 'flex', gap: 12, background: 'rgba(255,255,255,0.04)',
        borderRadius: 16, padding: 12, border: '1px solid rgba(255,255,255,0.08)',
      }}>
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && !e.shiftKey && sendMessage()}
          placeholder="Ask about past papers, topics, or request an exam..."
          disabled={loading}
          style={{
            flex: 1, background: 'transparent', border: 'none', outline: 'none',
            color: '#fff', fontSize: 14, padding: '8px 4px',
          }}
        />
        <button
          onClick={sendMessage}
          disabled={loading || !input.trim()}
          style={{
            background: loading ? 'rgba(99,102,241,0.4)' : 'linear-gradient(135deg,#6366f1,#8b5cf6)',
            border: 'none', borderRadius: 10, color: '#fff',
            padding: '8px 18px', fontSize: 14, fontWeight: 700, cursor: 'pointer',
          }}
        >
          Send
        </button>
      </div>
    </div>
  );
}

// ──────────────────────────────────────────────────────
// ROOT PAGE (multi-view layout)
// ──────────────────────────────────────────────────────
const NAV_ITEMS: { id: ActiveView; label: string; icon: string; desc: string }[] = [
  { id: 'search',  label: 'Search',       icon: '🔍', desc: 'Find past paper questions by topic or keyword' },
  { id: 'exam',    label: 'Exam Builder', icon: '📝', desc: 'Auto-generate a practice exam paper' },
  { id: 'grade',   label: 'Grade Answer', icon: '✅', desc: 'Submit your answer for AI marking' },
  { id: 'chat',    label: 'AI Tutor',     icon: '💬', desc: 'Chat with the LangGraph agent' },
];

export default function DashboardPage() {
  const [activeView, setActiveView] = useState<ActiveView>('search');
  const [gradeTarget, setGradeTarget] = useState<Question | null>(null);

  const handleGrade = (q: Question) => {
    setGradeTarget(q);
    setActiveView('grade');
  };

  const viewTitles: Record<ActiveView, string> = {
    search:  'Question Search',
    exam:    'Exam Builder',
    grade:   'Grade My Answer',
    chat:    'AI Tutor Chat',
  };

  return (
    <div style={{
      minHeight: '100vh',
      background: 'linear-gradient(135deg, #0f0f1a 0%, #1a1025 50%, #0a0f1e 100%)',
      fontFamily: "'Inter', system-ui, -apple-system, sans-serif",
      color: '#fff',
    }}>
      {/* Header */}
      <header style={{
        borderBottom: '1px solid rgba(255,255,255,0.07)',
        background: 'rgba(0,0,0,0.3)',
        backdropFilter: 'blur(20px)',
        position: 'sticky', top: 0, zIndex: 100,
      }}>
        <div style={{
          maxWidth: 1200, margin: '0 auto', padding: '0 24px',
          display: 'flex', alignItems: 'center', height: 60, gap: 24,
        }}>
          {/* Logo */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginRight: 16 }}>
            <div style={{
              width: 34, height: 34, borderRadius: 10,
              background: 'linear-gradient(135deg,#6366f1,#8b5cf6)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontSize: 18, fontWeight: 800,
            }}>
              E
            </div>
            <span style={{ fontWeight: 800, fontSize: 18, letterSpacing: '-0.5px' }}>EduQ</span>
            <span style={{
              background: 'rgba(99,102,241,0.2)', color: '#818cf8',
              borderRadius: 6, padding: '2px 8px', fontSize: 10, fontWeight: 700,
              border: '1px solid rgba(99,102,241,0.3)', letterSpacing: '0.08em',
            }}>
              IGCSE AI
            </span>
          </div>

          {/* Nav */}
          <nav style={{ display: 'flex', gap: 4 }}>
            {NAV_ITEMS.map(item => (
              <button
                key={item.id}
                title={item.desc}
                onClick={() => setActiveView(item.id)}
                style={{
                  display: 'flex', alignItems: 'center', gap: 7,
                  background: activeView === item.id
                    ? 'linear-gradient(135deg,rgba(99,102,241,0.25),rgba(139,92,246,0.25))'
                    : 'transparent',
                  border: activeView === item.id
                    ? '1px solid rgba(99,102,241,0.4)' : '1px solid transparent',
                  borderRadius: 10, color: activeView === item.id ? '#a5b4fc' : 'rgba(255,255,255,0.55)',
                  padding: '7px 14px', fontSize: 13.5, fontWeight: 600, cursor: 'pointer',
                  transition: 'all 0.18s',
                }}
                onMouseEnter={e => {
                  if (activeView !== item.id)
                    e.currentTarget.style.color = '#fff';
                }}
                onMouseLeave={e => {
                  if (activeView !== item.id)
                    e.currentTarget.style.color = 'rgba(255,255,255,0.55)';
                }}
              >
                <span>{item.icon}</span>
                <span>{item.label}</span>
              </button>
            ))}
          </nav>

          {/* Right badge */}
          <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 8 }}>
            <div style={{
              width: 8, height: 8, borderRadius: '50%', background: '#10b981',
              boxShadow: '0 0 8px #10b981',
            }} />
            <span style={{ color: 'rgba(255,255,255,0.4)', fontSize: 12 }}>
              LangGraph + Groq
            </span>
          </div>
        </div>
      </header>

      {/* Main */}
      <main style={{ maxWidth: 1200, margin: '0 auto', padding: '32px 24px' }}>
        {/* Page title */}
        <div style={{ marginBottom: 28 }}>
          <h1 style={{ margin: 0, fontSize: 24, fontWeight: 800, letterSpacing: '-0.5px' }}>
            {viewTitles[activeView]}
          </h1>
          <p style={{ margin: '6px 0 0', color: 'rgba(255,255,255,0.45)', fontSize: 14 }}>
            {NAV_ITEMS.find(n => n.id === activeView)?.desc}
          </p>
        </div>

        {/* View content */}
        {activeView === 'search' && <SearchView onGrade={handleGrade} />}
        {activeView === 'exam' && <ExamBuilderView />}
        {activeView === 'grade' && <GradeView initialQuestion={gradeTarget} />}
        {activeView === 'chat' && <ChatView />}
      </main>
    </div>
  );
}
