import { NextResponse } from 'next/server';
import { supabase } from '@/utils/supabase/client';

export const dynamic = 'force-dynamic';

export async function GET() {
    try {
        // Fetch all questions and join with paper metadata
        // This allows the frontend to easily group by Subject -> Paper -> Year
        const { data: questions, error } = await supabase
            .from('questions')
            .select(`
                *,
                papers (
                    subject_code,
                    year,
                    season,
                    paper_number,
                    variant
                )
            `)
            .order('created_at', { ascending: false });

        if (error) throw error;

        return NextResponse.json(questions);
    } catch (error: any) {
        return NextResponse.json({ error: error.message }, { status: 500 });
    }
}
