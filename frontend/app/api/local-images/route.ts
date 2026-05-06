import { NextResponse } from 'next/server';
import path from 'path';
import fs from 'fs';

// Lists all extracted question images grouped by paper
export async function GET() {
  const extractedDir = path.join(
    process.cwd(),
    '..',
    'backend',
    'data',
    'extracted_v3'
  );

  if (!fs.existsSync(extractedDir)) {
    return NextResponse.json({ papers: [], total: 0 });
  }

  const files = fs.readdirSync(extractedDir).filter(f => f.endsWith('.png'));

  // Group by paper ID: "0625_m23_qp_32_q4.png" → paper "0625_m23_qp_32"
  const papersMap: Record<string, { paper_id: string; questions: { q_num: number; filename: string; url: string }[] }> = {};

  for (const file of files) {
    // Match pattern like 0625_m23_qp_32_q4.png
    const match = file.match(/^(.+)_q(\d+)\.png$/);
    if (!match) continue;
    
    const paper_id = match[1];
    const q_num = parseInt(match[2]);

    if (!papersMap[paper_id]) {
      papersMap[paper_id] = { paper_id, questions: [] };
    }

    papersMap[paper_id].questions.push({
      q_num,
      filename: file,
      url: `/api/local-images/${file}`,
    });
  }

  // Sort questions within each paper
  const papers = Object.values(papersMap).map(p => ({
    ...p,
    questions: p.questions.sort((a, b) => a.q_num - b.q_num),
  })).sort((a, b) => a.paper_id.localeCompare(b.paper_id));

  return NextResponse.json({
    papers,
    total: files.length,
    paperCount: papers.length,
  });
}
