import { NextResponse } from 'next/server';
import { supabase } from '@/utils/supabase/client';

export const dynamic = 'force-dynamic';

export async function GET(
    request: Request,
    scope: { params: Promise<{ id: string }> }
) {
    const { id: paper_id } = await scope.params;

    try {
        const { data: questions, error } = await supabase
            .from('questions')
            .select('*')
            .eq('paper_id', paper_id)
            .order('question_number', { ascending: true })
            .order('sequence_order', { ascending: true });

        if (error) throw error;

        return NextResponse.json(questions);
    } catch (error: any) {
        return NextResponse.json({ error: error.message }, { status: 500 });
    }
}
