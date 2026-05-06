import { NextResponse } from 'next/server';
import { supabase } from '@/utils/supabase/client';

export const dynamic = 'force-dynamic';

export async function GET() {
    try {
        // 1. Count Papers
        const { count: paperCount, error: paperError } = await supabase
            .from('papers')
            .select('*', { count: 'exact', head: true });

        if (paperError) throw paperError;

        // 2. Count Questions
        const { count: questionCount, error: questionError } = await supabase
            .from('questions')
            .select('*', { count: 'exact', head: true });

        if (questionError) throw questionError;

        // 3. Count Images (Approximation: Questions with non-null image_path)
        // Note: In our new schema, almost all questions have images, so this tracks close to questionCount
        const { count: imageCount, error: imageError } = await supabase
            .from('questions')
            .select('*', { count: 'exact', head: true })
            .neq('image_path', '');

        if (imageError) throw imageError;

        return NextResponse.json({
            papers: paperCount || 0,
            questions: questionCount || 0,
            images: imageCount || 0
        });

    } catch (error: any) {
        console.error('Dashboard Stats Error:', error);
        return NextResponse.json({ error: error.message }, { status: 500 });
    }
}
