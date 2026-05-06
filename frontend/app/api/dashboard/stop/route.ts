import { NextResponse } from 'next/server';

// Match the key used in upload/route.ts
const PROCESS_KEY = Symbol.for('ingestion_process');
const globalAny: any = global;

export async function POST(req: Request) {
    try {
        if (!globalAny[PROCESS_KEY]) {
            return NextResponse.json({ message: "No ingestion process running." });
        }

        const pid = globalAny[PROCESS_KEY].pid;
        if (pid) {
            process.kill(pid);
            delete globalAny[PROCESS_KEY];
            console.log(`[Ingest]: Process ${pid} terminated by user.`);
            return NextResponse.json({ message: "Ingestion stopped successfully." });
        }

        return NextResponse.json({ message: "No active process ID found." });

    } catch (error: any) {
        return NextResponse.json({ error: error.message }, { status: 500 });
    }
}
