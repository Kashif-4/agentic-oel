import { NextResponse } from 'next/server';
import { writeFile } from 'fs/promises';
import { join } from 'path';
import { spawn } from 'child_process';

// Use a global variable to store the ingestion process properly in Next.js dev server context
// Note: In production (serverless/edge), this won't persist, but for local dev (the user's case), it works.
// Using a symbol or globalThis avoids redeclaration issues on HMR
const PROCESS_KEY = Symbol.for('ingestion_process');
const globalAny: any = global;

export async function POST(req: Request) {
    try {
        const formData = await req.formData();
        const file = formData.get('file') as File;

        if (!file) {
            return NextResponse.json({ error: "No file uploaded" }, { status: 400 });
        }

        // Stop any running process first
        if (globalAny[PROCESS_KEY]) {
            try {
                process.kill(globalAny[PROCESS_KEY].pid);
                console.log('Terminated previous ingestion process.');
            } catch (e) {
                // Ignore if already dead
            }
        }

        const bytes = await file.arrayBuffer();
        const buffer = Buffer.from(bytes);

        const backendDir = join(process.cwd(), '..', 'backend');
        const backendDataDir = join(backendDir, 'data');
        const filePath = join(backendDataDir, file.name);

        await writeFile(filePath, buffer);
        console.log(`Saved file to ${filePath}`);

        const scriptPath = join(backendDir, 'scripts', 'ingest.py');
        const venvPython = join(backendDir, 'venv', 'Scripts', 'python.exe');

        console.log(`Starting Ingestion Process (Unbuffered): ${venvPython} -u ${scriptPath} "${file.name}"`);

        const ingestionProcess = spawn(venvPython, ['-u', scriptPath, file.name], {
            cwd: backendDir,
            shell: true
        });

        // Store PID globally
        globalAny[PROCESS_KEY] = ingestionProcess;

        ingestionProcess.stdout.on('data', (data) => {
            const output = data.toString();
            process.stdout.write(`[Ingest]: ${output}`);
        });

        ingestionProcess.stderr.on('data', (data) => {
            const output = data.toString();
            process.stderr.write(`[Ingest Error]: ${output}`);
        });

        ingestionProcess.on('close', (code) => {
            console.log(`Ingestion exited with code ${code}`);
            if (globalAny[PROCESS_KEY] === ingestionProcess) {
                delete globalAny[PROCESS_KEY];
            }
        });

        return NextResponse.json({
            success: true,
            message: "File uploaded. Ingestion started. Use the 'Stop' button to cancel anytime."
        });

    } catch (error: any) {
        console.error("Upload Error:", error);
        return NextResponse.json({ error: error.message }, { status: 500 });
    }
}
