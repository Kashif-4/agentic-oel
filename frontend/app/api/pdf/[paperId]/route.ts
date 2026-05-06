import { NextRequest } from 'next/server';

const SUPABASE_URL = process.env.NEXT_PUBLIC_SUPABASE_URL;
const BUCKET = 'papers'; // your Supabase Storage bucket name

export async function GET(
    req: NextRequest,
    { params }: { params: Promise<{ paperId: string }> }
) {
    const { paperId } = await params;

    // Sanitize: only allow alphanumeric, underscores, hyphens
    if (!/^[a-zA-Z0-9_\-]+$/.test(paperId)) {
        return new Response('Invalid paper ID', { status: 400 });
    }

    if (!SUPABASE_URL) {
        return new Response('Storage not configured', { status: 500 });
    }

    const pdfUrl = `${SUPABASE_URL}/storage/v1/object/public/${BUCKET}/${paperId}.pdf`;

    // Redirect browser to the public Supabase Storage URL
    return Response.redirect(pdfUrl, 302);
}

