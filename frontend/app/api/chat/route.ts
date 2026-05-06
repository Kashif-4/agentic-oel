import { google } from '@ai-sdk/google';
import { streamText, embed } from 'ai';
import { supabase } from '@/utils/supabase/client';

export const maxDuration = 60;


export async function POST(req: Request) {
    try {
        const { messages } = await req.json();

        // Sanitize messages to standard CoreMessage format
        const coreMessages = messages.map((m: any) => {
            let content = m.content;
            if (!content && m.parts) {
                content = m.parts
                    .filter((p: any) => p.type === 'text')
                    .map((p: any) => p.text)
                    .join('');
            }
            return { role: m.role, content: content || '' };
        });

        const lastMessage = coreMessages[coreMessages.length - 1];
        const userQuery = lastMessage.content;

        // 1. Generate Embedding
        let embedding: number[] = [];
        try {
            const { embedding: queryEmbedding } = await embed({
                model: google.textEmbeddingModel('gemini-embedding-001'),
                value: userQuery,
            });
            embedding = queryEmbedding;
        } catch (error) {
            console.error('Embedding failed:', error);
        }

        // 1.5 Extract Metadata Filters
        const yearMatch = userQuery.match(/\b(20[1-2][0-9])\b/);
        const seasonMatch = userQuery.match(/\b(summer|winter|may|june|march|nov|october)\b/i);

        const filterYear = yearMatch ? parseInt(yearMatch[0]) : null;
        let filterSeason = null;
        if (seasonMatch) {
            const s = seasonMatch[0].toLowerCase();
            if (s.includes('sum') || s.includes('may') || s.includes('jun')) filterSeason = 's';
            else if (s.includes('win') || s.includes('nov') || s.includes('oct')) filterSeason = 'w';
            else if (s.includes('mar')) filterSeason = 'm';
        }

        console.log(`Filters detected: Year=${filterYear}, Season=${filterSeason}`);

        // 2. Vector Search — raised threshold to 0.62, max 3 results
        const { data: parts, error } = await supabase.rpc('match_questions', {
            query_embedding: embedding,
            match_threshold: 0.62,
            match_count: 3,
            filter_year: filterYear,
            filter_season: filterSeason,
            filter_paper_id: null
        });

        if (error) {
            console.error('Supabase search failed:', error);
        } else {
            console.log('RAG Results count:', parts?.length);
            parts?.forEach((p: any) => console.log(`  Q${p.question_number} | sim=${p.similarity?.toFixed(3)} | ${p.paper_id}`));
        }

        let contextBlock = '';

        if (parts && parts.length > 0) {
            // Collect images per question DURING deduplication
            const uniqueQuestions = new Map();

            for (const p of parts) {
                const key = `${p.paper_id}_${p.question_number}`;
                if (!uniqueQuestions.has(key)) {
                    uniqueQuestions.set(key, {
                        paper_id: p.paper_id,
                        question_number: p.question_number,
                        year: p.year,
                        season: p.season,
                        similarity: p.similarity,
                    });
                }
            }

            // Fetch ALL pages per unique question IN PARALLEL to get every image
            const validQuestions = await Promise.all(
                Array.from(uniqueQuestions.values()).map(async (q: any) => {
                    const { data: allParts } = await supabase
                        .from('questions')
                        .select('image_path, sequence_order')
                        .eq('paper_id', q.paper_id)
                        .eq('question_number', q.question_number)
                        .order('sequence_order', { ascending: true });

                    const images = [...new Set(
                        (allParts ?? [])
                            .map((r: any) => r.image_path)
                            .filter((url: string) => url && url.length > 0)
                    )];

                    return { ...q, images };
                })
            );

            contextBlock = `
Here are the most relevant past paper questions found:

${validQuestions.map((q: any, i: number) => {
                const seasonLabel = q.season === 's' ? 'May/June' : q.season === 'w' ? 'Oct/Nov' : 'Feb/Mar';
                const parts_id = q.paper_id?.split('_') || [];
                const paperNum = parts_id[3] ? parts_id[3][0] : '?';
                const variant = parts_id[3]?.slice(1) || '?';
                const source = `${seasonLabel} ${q.year} — Paper ${paperNum}, Variant ${variant}`;
                return `
### Match ${i + 1} (${(q.similarity * 100).toFixed(0)}% relevant)
**Question ${q.question_number}** | ${source} | [📄 View Paper](/api/pdf/${q.paper_id})

${q.images.map((url: string) => `![Q${q.question_number}](${url})`).join(' ')}
`;
            }).join('\n---\n')}
`;
        } else {
            contextBlock = "No relevant past paper questions found in the database.";
        }

        // 3. Stream Response with Gemini
        const result = streamText({
            model: google('models/gemini-2.5-flash'),
            messages: coreMessages,
            system: `
You are a helpful Past Paper Question Assistant.

CONTEXT:
${contextBlock}

INSTRUCTIONS:
1.  You MUST only use questions from the CONTEXT above. NEVER make up, hallucinate, or invent questions.
2.  If the CONTEXT says "No relevant past paper questions found", tell the user no matching questions were found. Do NOT generate fake questions.
3.  If the user greets you or asks something unrelated to past papers, respond naturally without showing any questions.
4.  Only include markdown images if the URL is explicitly in the CONTEXT. Never invent image URLs.
5.  Always include the [📄 View Paper] link exactly as it appears in the CONTEXT — do not remove or alter it.

REQUIRED OUTPUT FORMAT per question:

### Question [Number]
**Source:** [source label] | [📄 View Paper](/api/pdf/[paper_id copied exactly from context])

[Show ALL markdown images from context in order — do not alter URLs]

---
        `,
        });

        console.log("Streaming response...");
        return result.toUIMessageStreamResponse();
    } catch (e: any) {
        console.error("Critical error in chat route:", e);
        return Response.json({ error: e.message }, { status: 500 });
    }
}
