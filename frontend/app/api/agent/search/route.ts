import { NextRequest, NextResponse } from 'next/server';
import { createClient } from '@supabase/supabase-js';

const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_KEY || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
);

// GET /api/agent/search?q=radioactivity&limit=10&topic=Nuclear+Physics&year=24
export async function GET(req: NextRequest) {
  const { searchParams } = new URL(req.url);
  const query = searchParams.get('q');
  const limit = parseInt(searchParams.get('limit') || '10');
  const topic = searchParams.get('topic');
  const year = searchParams.get('year');

  if (!query) {
    // Return all questions with optional filters (browse mode)
    let builder = supabase
      .from('questions')
      .select('paper_id, question_number, content_description, topic_tags, marks, image_path')
      .order('paper_id', { ascending: true })
      .limit(limit);

    if (topic) builder = builder.contains('topic_tags', [topic]);
    if (year) builder = builder.like('paper_id', `%_${year}_%`);

    const { data, error } = await builder;
    if (error) {
      console.error("[search/api] Supabase error:", error);
      return NextResponse.json({ error: error.message }, { status: 500 });
    }

    // Deduplicate
    const seen = new Set<string>();
    const unique = (data || []).map(r => ({
      ...r,
      marks: r.marks || 0 // Default to 0 if null/missing
    })).filter(r => {
      const k = `${r.paper_id}_${r.question_number}`;
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    });

    return NextResponse.json({ results: unique, total: unique.length });
  }

  // Semantic search via Python embedder
  // For now return DB results filtered by topic/year as fallback
  let builder = supabase
    .from('questions')
    .select('paper_id, question_number, content_description, topic_tags, marks, image_path')
    .textSearch('content_description', query, { type: 'websearch' })
    .limit(limit);

  if (topic) builder = builder.contains('topic_tags', [topic]);
  if (year) builder = builder.like('paper_id', `%_${year}_%`);

  const { data, error } = await builder;
  if (error) {
    // Fallback to simple ilike
    const { data: fallback } = await supabase
      .from('questions')
      .select('paper_id, question_number, content_description, topic_tags, marks, image_path')
      .ilike('content_description', `%${query}%`)
      .limit(limit);
    return NextResponse.json({ results: fallback || [], total: (fallback || []).length });
  }

  const seen = new Set<string>();
  const unique = (data || []).filter(r => {
    const k = `${r.paper_id}_${r.question_number}`;
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });

  return NextResponse.json({ results: unique, total: unique.length });
}
