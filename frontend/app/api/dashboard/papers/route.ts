import { NextResponse } from 'next/server';
import { supabase } from '@/utils/supabase/client';

export const dynamic = 'force-dynamic';

export async function GET() {
    try {
        const { data: papers, error } = await supabase
            .from('papers')
            .select('*')
            .order('year', { ascending: false })
            .order('season', { ascending: true });

        if (error) throw error;

        return NextResponse.json(papers);
    } catch (error: any) {
        return NextResponse.json({ error: error.message }, { status: 500 });
    }
}
