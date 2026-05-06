'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';

interface Question {
  q_num: number;
  filename: string;
  url: string;
}

interface Paper {
  paper_id: string;
  questions: Question[];
}

interface GalleryData {
  papers: Paper[];
  total: number;
  paperCount: number;
}

export default function GalleryPage() {
  const [data, setData] = useState<GalleryData | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedPaper, setSelectedPaper] = useState<string | null>(null);
  const [lightbox, setLightbox] = useState<Question | null>(null);

  useEffect(() => {
    fetch('/api/local-images')
      .then(r => r.json())
      .then(d => {
        setData(d);
        if (d.papers.length > 0) setSelectedPaper(d.papers[0].paper_id);
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, []);

  const activePaper = data?.papers.find(p => p.paper_id === selectedPaper);

  // Parse paper metadata from ID like "0625_m23_qp_32"
  const parsePaperId = (id: string) => {
    const parts = id.split('_');
    const seasonMap: Record<string, string> = { m: 'Mar', s: 'Jun', w: 'Nov' };
    const season = seasonMap[parts[1]?.[0]] || parts[1]?.[0]?.toUpperCase();
    const year = parts[1] ? `20${parts[1].slice(1)}` : '';
    const paper = parts[3] ? `Paper ${parts[3][0]}` : '';
    const variant = parts[3]?.[1] ? `V${parts[3][1]}` : '';
    return { season, year, paper, variant };
  };

  return (
    <div style={{ minHeight: '100vh', background: '#0f0f15', color: '#e2e8f0', fontFamily: 'Inter, sans-serif' }}>
      {/* Header */}
      <div style={{
        padding: '24px 32px',
        borderBottom: '1px solid rgba(255,255,255,0.08)',
        display: 'flex',
        alignItems: 'center',
        gap: '16px',
        background: 'rgba(255,255,255,0.02)',
        backdropFilter: 'blur(12px)',
        position: 'sticky',
        top: 0,
        zIndex: 10
      }}>
        <Link href="/dashboard" style={{ color: '#6366f1', fontSize: '14px', textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '6px' }}>
          ← Dashboard
        </Link>
        <div style={{ width: '1px', height: '20px', background: 'rgba(255,255,255,0.15)' }} />
        <div>
          <h1 style={{ fontSize: '20px', fontWeight: 700, margin: 0, background: 'linear-gradient(135deg, #818cf8, #a78bfa)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>
            Extracted Questions Gallery
          </h1>
          <p style={{ fontSize: '13px', color: '#64748b', margin: '2px 0 0' }}>
            {loading ? 'Loading...' : `${data?.total ?? 0} questions across ${data?.paperCount ?? 0} papers — local extraction preview`}
          </p>
        </div>
      </div>

      <div style={{ display: 'flex', height: 'calc(100vh - 81px)' }}>
        {/* Left Sidebar — Paper List */}
        <div style={{
          width: '280px', flexShrink: 0, borderRight: '1px solid rgba(255,255,255,0.08)',
          overflowY: 'auto', padding: '16px 12px', display: 'flex', flexDirection: 'column', gap: '4px'
        }}>
          <p style={{ fontSize: '11px', fontWeight: 600, color: '#475569', letterSpacing: '0.08em', textTransform: 'uppercase', padding: '0 8px 8px', margin: 0 }}>
            Papers ({data?.paperCount ?? 0})
          </p>
          {loading && Array.from({ length: 8 }).map((_, i) => (
            <div key={i} style={{ height: '56px', borderRadius: '8px', background: 'rgba(255,255,255,0.04)', margin: '2px 0', animation: 'pulse 1.5s infinite' }} />
          ))}
          {data?.papers.map(p => {
            const { season, year, paper, variant } = parsePaperId(p.paper_id);
            const isActive = p.paper_id === selectedPaper;
            return (
              <button
                key={p.paper_id}
                onClick={() => setSelectedPaper(p.paper_id)}
                style={{
                  width: '100%', textAlign: 'left', padding: '10px 12px', borderRadius: '8px', border: 'none', cursor: 'pointer',
                  background: isActive ? 'rgba(99,102,241,0.15)' : 'transparent',
                  borderLeft: isActive ? '3px solid #6366f1' : '3px solid transparent',
                  transition: 'all 0.15s ease',
                  color: isActive ? '#a5b4fc' : '#94a3b8',
                }}
              >
                <div style={{ fontSize: '13px', fontWeight: 600, color: isActive ? '#c7d2fe' : '#e2e8f0', marginBottom: '2px' }}>
                  {season} {year} — {paper} {variant}
                </div>
                <div style={{ fontSize: '11px', color: '#475569', display: 'flex', justifyContent: 'space-between' }}>
                  <span>{p.paper_id.split('_')[0]}</span>
                  <span style={{ background: isActive ? 'rgba(99,102,241,0.3)' : 'rgba(255,255,255,0.06)', padding: '1px 6px', borderRadius: '4px', color: isActive ? '#a5b4fc' : '#64748b' }}>
                    {p.questions.length}Q
                  </span>
                </div>
              </button>
            );
          })}
        </div>

        {/* Main Content — Question Grid */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '24px' }}>
          {activePaper && (
            <>
              <div style={{ marginBottom: '24px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div>
                  <h2 style={{ margin: 0, fontSize: '18px', fontWeight: 700, color: '#e2e8f0' }}>{activePaper.paper_id}</h2>
                  <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: '13px' }}>{activePaper.questions.length} questions extracted • Click any image to enlarge</p>
                </div>
                <div style={{ padding: '6px 14px', borderRadius: '20px', background: 'rgba(34,197,94,0.15)', border: '1px solid rgba(34,197,94,0.3)', color: '#4ade80', fontSize: '12px', fontWeight: 600 }}>
                  Extracted Locally
                </div>
              </div>

              {/* Question list - single column for reliability */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                {activePaper.questions.map(q => (
                  <div
                    key={q.filename}
                    onClick={() => setLightbox(q)}
                    style={{
                      borderRadius: '12px', overflow: 'hidden',
                      border: '1px solid rgba(255,255,255,0.08)', cursor: 'pointer',
                      background: 'rgba(255,255,255,0.03)',
                      transition: 'all 0.2s ease',
                      boxShadow: '0 4px 20px rgba(0,0,0,0.3)',
                    }}
                    onMouseEnter={e => {
                      (e.currentTarget as HTMLDivElement).style.border = '1px solid rgba(99,102,241,0.4)';
                      (e.currentTarget as HTMLDivElement).style.boxShadow = '0 8px 30px rgba(99,102,241,0.2)';
                    }}
                    onMouseLeave={e => {
                      (e.currentTarget as HTMLDivElement).style.border = '1px solid rgba(255,255,255,0.08)';
                      (e.currentTarget as HTMLDivElement).style.boxShadow = '0 4px 20px rgba(0,0,0,0.3)';
                    }}
                  >
                    {/* Question badge */}
                    <div style={{ padding: '10px 14px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
                      <span style={{ fontSize: '13px', fontWeight: 700, color: '#a5b4fc' }}>Question {q.q_num}</span>
                      <span style={{ fontSize: '11px', color: '#475569' }}>Click to enlarge</span>
                    </div>
                    {/* Image — no lazy loading, it causes issues with this layout */}
                    <img
                      src={q.url}
                      alt={`Question ${q.q_num}`}
                      style={{ width: '100%', display: 'block', background: '#fff' }}
                    />
                  </div>
                ))}
              </div>
            </>
          )}

          {!loading && !activePaper && (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: '16px', color: '#475569' }}>
              <div style={{ fontSize: '48px' }}>📂</div>
              <p style={{ fontSize: '16px', fontWeight: 600 }}>No extracted images found</p>
              <p style={{ fontSize: '13px' }}>Run <code style={{ background: 'rgba(255,255,255,0.05)', padding: '2px 8px', borderRadius: '4px' }}>python backend/scripts/extract_images.py</code> first</p>
            </div>
          )}
        </div>
      </div>

      {/* Lightbox */}
      {lightbox && (
        <div
          onClick={() => setLightbox(null)}
          style={{
            position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.92)', zIndex: 100,
            display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '32px',
            cursor: 'zoom-out',
            backdropFilter: 'blur(8px)',
          }}
        >
          <div style={{ maxWidth: '900px', width: '100%' }} onClick={e => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
              <span style={{ fontWeight: 700, fontSize: '16px', color: '#a5b4fc' }}>Question {lightbox.q_num}</span>
              <button
                onClick={() => setLightbox(null)}
                style={{ background: 'rgba(255,255,255,0.1)', border: 'none', color: '#e2e8f0', cursor: 'pointer', padding: '6px 12px', borderRadius: '6px', fontSize: '13px' }}
              >
                Close ✕
              </button>
            </div>
            <img
              src={lightbox.url}
              alt={`Question ${lightbox.q_num}`}
              style={{ width: '100%', borderRadius: '12px', boxShadow: '0 24px 80px rgba(0,0,0,0.8)', background: '#fff' }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
